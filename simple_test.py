#!/usr/bin/env python3
import requests
import json
import base64

BASE_URL = "http://localhost:8001/api"

def test_registration_and_login():
    print("Testing registration...")
    
    # Test registration
    import time
    reg_data = {
        "email": f"testuser{int(time.time())}@example.com",
        "password": "password123",
        "full_name": "Test User"
    }
    
    response = requests.post(f"{BASE_URL}/register", json=reg_data, timeout=10)
    print(f"Registration status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        token = data["access_token"]
        print(f"✅ Registration successful, token: {token[:20]}...")
        
        # Test creating meeting
        print("\nTesting meeting creation...")
        headers = {"Authorization": f"Bearer {token}"}
        meeting_data = {
            "title": "Test Meeting",
            "audio_data": base64.b64encode(b"mock_audio").decode(),
            "duration": 60.0
        }
        
        meeting_response = requests.post(f"{BASE_URL}/meetings", params=meeting_data, headers=headers, timeout=10)
        print(f"Meeting creation status: {meeting_response.status_code}")
        if meeting_response.status_code == 200:
            meeting = meeting_response.json()
            meeting_id = meeting["id"]
            print(f"✅ Meeting created: {meeting_id}")
            
            # Test AI processing
            print("\nTesting AI processing...")
            process_response = requests.post(f"{BASE_URL}/meetings/{meeting_id}/process", headers=headers, timeout=30)
            print(f"AI processing status: {process_response.status_code}")
            if process_response.status_code == 200:
                print("✅ AI processing successful")
                
                # Test translation
                print("\nTesting translation...")
                translate_data = {
                    "target_language": "Spanish",
                    "language_code": "es"
                }
                translate_response = requests.post(f"{BASE_URL}/meetings/{meeting_id}/translate", params=translate_data, headers=headers, timeout=30)
                print(f"Translation status: {translate_response.status_code}")
                if translate_response.status_code == 200:
                    print("✅ Translation successful")
                else:
                    print(f"❌ Translation failed: {translate_response.text}")
            else:
                print(f"❌ AI processing failed: {process_response.text}")
        else:
            print(f"❌ Meeting creation failed: {meeting_response.text}")
    else:
        print(f"❌ Registration failed: {response.text}")

if __name__ == "__main__":
    test_registration_and_login()