from fastapi import FastAPI, APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timedelta
from passlib.context import CryptContext
from jose import JWTError, jwt
import json
import base64
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Security
SECRET_KEY = os.environ.get('JWT_SECRET', 'your-secret-key')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30 * 24 * 60  # 30 days

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)
security = HTTPBearer()

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Models
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    full_name: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = True

class UserInDB(User):
    hashed_password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: User

class AudioUpload(BaseModel):
    audio_data: str  # base64 encoded audio
    duration: float
    meeting_title: str
    meeting_date: datetime = Field(default_factory=datetime.utcnow)

class Meeting(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    audio_data: str
    duration: float
    transcript: Optional[str] = None
    summary: Optional[str] = None
    action_items: Optional[List[str]] = None
    translated_summaries: Optional[Dict[str, str]] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    processed: bool = False

class ProcessAudioRequest(BaseModel):
    meeting_id: str

class TranslateRequest(BaseModel):
    meeting_id: str
    target_language: str
    language_code: str

# Auth functions
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    # Truncate password to 72 bytes for bcrypt compatibility
    if len(password.encode('utf-8')) > 72:
        password = password.encode('utf-8')[:72].decode('utf-8', errors='ignore')
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = await db.users.find_one({"email": email})
    if user is None:
        raise credentials_exception
    return User(**user)

# Auth routes
@api_router.post("/register", response_model=Token)
async def register(user: UserCreate):
    # Check if user exists
    existing_user = await db.users.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(user.password)
    user_dict = {
        "id": str(uuid.uuid4()),
        "email": user.email,
        "full_name": user.full_name,
        "hashed_password": hashed_password,
        "created_at": datetime.utcnow(),
        "is_active": True
    }
    
    await db.users.insert_one(user_dict)
    
    # Create access token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    user_obj = User(**user_dict)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_obj
    }

@api_router.post("/login", response_model=Token)
async def login(user_credentials: UserLogin):
    user = await db.users.find_one({"email": user_credentials.email})
    if not user or not verify_password(user_credentials.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["email"]}, expires_delta=access_token_expires
    )
    
    user_obj = User(**user)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_obj
    }

@api_router.get("/me", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user

# Meeting routes
@api_router.post("/meetings", response_model=Meeting)
async def create_meeting(
    title: str,
    audio_data: str,
    duration: float,
    current_user: User = Depends(get_current_user)
):
    meeting_dict = {
        "id": str(uuid.uuid4()),
        "user_id": current_user.id,
        "title": title,
        "audio_data": audio_data,
        "duration": duration,
        "created_at": datetime.utcnow(),
        "processed": False
    }
    
    await db.meetings.insert_one(meeting_dict)
    return Meeting(**meeting_dict)

@api_router.get("/meetings", response_model=List[Meeting])
async def get_meetings(current_user: User = Depends(get_current_user)):
    meetings = await db.meetings.find({"user_id": current_user.id}).sort("created_at", -1).to_list(100)
    return [Meeting(**meeting) for meeting in meetings]

@api_router.get("/meetings/{meeting_id}", response_model=Meeting)
async def get_meeting(meeting_id: str, current_user: User = Depends(get_current_user)):
    meeting = await db.meetings.find_one({"id": meeting_id, "user_id": current_user.id})
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return Meeting(**meeting)

@api_router.post("/meetings/{meeting_id}/process")
async def process_audio(meeting_id: str, current_user: User = Depends(get_current_user)):
    meeting = await db.meetings.find_one({"id": meeting_id, "user_id": current_user.id})
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    
    try:
        # Initialize LLM Chat
        emergent_key = os.environ.get('EMERGENT_LLM_KEY')
        chat = LlmChat(
            api_key=emergent_key,
            session_id=f"meeting-{meeting_id}",
            system_message="You are an AI assistant specialized in creating meeting summaries and action items from transcripts."
        ).with_model("openai", "gpt-4o")
        
        # For now, simulate transcript (in real app would use Whisper API)
        mock_transcript = "This is a simulated transcript of the meeting. We discussed project progress, budget allocation, and upcoming deadlines. John mentioned the marketing campaign needs review. Sarah suggested weekly team meetings. Action items include: review marketing materials, schedule weekly meetings, and finalize budget by Friday."
        
        # Generate summary using AI
        summary_prompt = UserMessage(
            text=f"Please analyze the following meeting transcript and provide:\n1. A concise summary (3-4 sentences)\n2. Key action items (as a bulleted list)\n3. Important decisions made\n\nTranscript: {mock_transcript}"
        )
        
        ai_response = await chat.send_message(summary_prompt)
        
        # Extract action items (simple parsing)
        action_items = []
        lines = ai_response.split('\n')
        in_action_section = False
        for line in lines:
            if 'action' in line.lower() and ('item' in line.lower() or 'todo' in line.lower()):
                in_action_section = True
                continue
            if in_action_section and line.strip().startswith(('-', '•', '*')):
                action_items.append(line.strip()[1:].strip())
        
        # Update meeting with processed data
        update_data = {
            "transcript": mock_transcript,
            "summary": ai_response,
            "action_items": action_items,
            "processed": True
        }
        
        await db.meetings.update_one(
            {"id": meeting_id},
            {"$set": update_data}
        )
        
        return {"message": "Audio processed successfully", "summary": ai_response}
        
    except Exception as e:
        logging.error(f"Error processing audio: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing audio: {str(e)}")

@api_router.post("/meetings/{meeting_id}/translate")
async def translate_summary(
    meeting_id: str,
    target_language: str,
    language_code: str,
    current_user: User = Depends(get_current_user)
):
    meeting = await db.meetings.find_one({"id": meeting_id, "user_id": current_user.id})
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    
    if not meeting.get("summary"):
        raise HTTPException(status_code=400, detail="Meeting must be processed first")
    
    try:
        emergent_key = os.environ.get('EMERGENT_LLM_KEY')
        chat = LlmChat(
            api_key=emergent_key,
            session_id=f"translate-{meeting_id}",
            system_message=f"You are a professional translator. Translate the given text to {target_language} while maintaining the meaning and structure."
        ).with_model("openai", "gpt-4o")
        
        translate_prompt = UserMessage(
            text=f"Please translate the following meeting summary to {target_language}:\n\n{meeting['summary']}"
        )
        
        translated_text = await chat.send_message(translate_prompt)
        
        # Update meeting with translation
        translated_summaries = meeting.get("translated_summaries", {})
        translated_summaries[language_code] = translated_text
        
        await db.meetings.update_one(
            {"id": meeting_id},
            {"$set": {"translated_summaries": translated_summaries}}
        )
        
        return {
            "message": "Translation completed",
            "translated_text": translated_text,
            "language": target_language
        }
        
    except Exception as e:
        logging.error(f"Error translating summary: {e}")
        raise HTTPException(status_code=500, detail=f"Error translating: {str(e)}")

@api_router.delete("/meetings/{meeting_id}")
async def delete_meeting(meeting_id: str, current_user: User = Depends(get_current_user)):
    result = await db.meetings.delete_one({"id": meeting_id, "user_id": current_user.id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return {"message": "Meeting deleted successfully"}

# Health check
@api_router.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow()}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()