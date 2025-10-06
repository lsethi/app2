#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for Meeting Assistant
Tests all authentication, meeting management, AI processing, and translation features
"""

import requests
import json
import base64
import time
from datetime import datetime
import uuid

# Configuration
BASE_URL = "http://localhost:8001/api"
TEST_USER_EMAIL = "testuser@meetingassistant.com"
TEST_USER_PASSWORD = "SecurePassword123!"
TEST_USER_NAME = "Test User"

class MeetingAssistantTester:
    def __init__(self):
        self.base_url = BASE_URL
        self.auth_token = None
        self.test_user_id = None
        self.test_meeting_id = None
        self.session = requests.Session()
        
    def log_test(self, test_name, status, details=""):
        """Log test results"""
        status_symbol = "✅" if status == "PASS" else "❌"
        print(f"{status_symbol} {test_name}: {details}")
        
    def make_request(self, method, endpoint, data=None, headers=None, auth_required=True, use_params=False):
        """Make HTTP request with proper headers"""
        url = f"{self.base_url}{endpoint}"
        request_headers = {"Content-Type": "application/json"}
        
        if auth_required and self.auth_token:
            request_headers["Authorization"] = f"Bearer {self.auth_token}"
            
        if headers:
            request_headers.update(headers)
            
        try:
            if method.upper() == "GET":
                response = self.session.get(url, headers=request_headers)
            elif method.upper() == "POST":
                if use_params:
                    response = self.session.post(url, params=data, headers=request_headers)
                else:
                    response = self.session.post(url, json=data, headers=request_headers)
            elif method.upper() == "DELETE":
                response = self.session.delete(url, headers=request_headers)
            else:
                raise ValueError(f"Unsupported method: {method}")
                
            return response
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return None

    def test_health_check(self):
        """Test basic health check endpoint"""
        print("\n=== HEALTH CHECK ===")
        response = self.make_request("GET", "/health", auth_required=False)
        
        if response and response.status_code == 200:
            data = response.json()
            if "status" in data and data["status"] == "healthy":
                self.log_test("Health Check", "PASS", "Backend is healthy")
                return True
            else:
                self.log_test("Health Check", "FAIL", f"Unexpected response: {data}")
        else:
            self.log_test("Health Check", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_user_registration(self):
        """Test user registration"""
        print("\n=== USER REGISTRATION ===")
        
        # Test valid registration
        registration_data = {
            "email": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD,
            "full_name": TEST_USER_NAME
        }
        
        response = self.make_request("POST", "/register", registration_data, auth_required=False)
        
        if response and response.status_code == 200:
            data = response.json()
            if "access_token" in data and "user" in data:
                self.auth_token = data["access_token"]
                self.test_user_id = data["user"]["id"]
                self.log_test("User Registration", "PASS", f"User registered with ID: {self.test_user_id}")
                return True
            else:
                self.log_test("User Registration", "FAIL", f"Missing required fields in response: {data}")
        else:
            self.log_test("User Registration", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_duplicate_registration(self):
        """Test duplicate email registration"""
        print("\n=== DUPLICATE REGISTRATION TEST ===")
        
        registration_data = {
            "email": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD,
            "full_name": TEST_USER_NAME
        }
        
        response = self.make_request("POST", "/register", registration_data, auth_required=False)
        
        if response and response.status_code == 400:
            data = response.json()
            if "Email already registered" in data.get("detail", ""):
                self.log_test("Duplicate Registration", "PASS", "Correctly rejected duplicate email")
                return True
            else:
                self.log_test("Duplicate Registration", "FAIL", f"Unexpected error message: {data}")
        else:
            self.log_test("Duplicate Registration", "FAIL", f"Expected 400, got: {response.status_code if response else 'No response'}")
        return False

    def test_user_login(self):
        """Test user login"""
        print("\n=== USER LOGIN ===")
        
        login_data = {
            "email": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD
        }
        
        response = self.make_request("POST", "/login", login_data, auth_required=False)
        
        if response and response.status_code == 200:
            data = response.json()
            if "access_token" in data and "user" in data:
                self.auth_token = data["access_token"]
                self.log_test("User Login", "PASS", "Login successful")
                return True
            else:
                self.log_test("User Login", "FAIL", f"Missing required fields: {data}")
        else:
            self.log_test("User Login", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_invalid_login(self):
        """Test login with invalid credentials"""
        print("\n=== INVALID LOGIN TEST ===")
        
        login_data = {
            "email": TEST_USER_EMAIL,
            "password": "WrongPassword123!"
        }
        
        response = self.make_request("POST", "/login", login_data, auth_required=False)
        
        if response and response.status_code == 401:
            data = response.json()
            if "Incorrect email or password" in data.get("detail", ""):
                self.log_test("Invalid Login", "PASS", "Correctly rejected invalid credentials")
                return True
            else:
                self.log_test("Invalid Login", "FAIL", f"Unexpected error message: {data}")
        else:
            self.log_test("Invalid Login", "FAIL", f"Expected 401, got: {response.status_code if response else 'No response'}")
        return False

    def test_protected_route(self):
        """Test accessing protected route with valid token"""
        print("\n=== PROTECTED ROUTE TEST ===")
        
        response = self.make_request("GET", "/me")
        
        if response and response.status_code == 200:
            data = response.json()
            if "email" in data and data["email"] == TEST_USER_EMAIL:
                self.log_test("Protected Route Access", "PASS", f"Retrieved user data: {data['full_name']}")
                return True
            else:
                self.log_test("Protected Route Access", "FAIL", f"Unexpected user data: {data}")
        else:
            self.log_test("Protected Route Access", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_unauthorized_access(self):
        """Test accessing protected route without token"""
        print("\n=== UNAUTHORIZED ACCESS TEST ===")
        
        # Temporarily remove token
        original_token = self.auth_token
        self.auth_token = None
        
        response = self.make_request("GET", "/me")
        
        # Restore token
        self.auth_token = original_token
        
        if response and response.status_code == 403:
            self.log_test("Unauthorized Access", "PASS", "Correctly blocked unauthorized access")
            return True
        else:
            self.log_test("Unauthorized Access", "FAIL", f"Expected 403, got: {response.status_code if response else 'No response'}")
        return False

    def test_create_meeting(self):
        """Test creating a new meeting"""
        print("\n=== CREATE MEETING ===")
        
        # Create sample base64 audio data (mock)
        sample_audio = base64.b64encode(b"mock_audio_data_for_testing").decode()
        
        meeting_data = {
            "title": "Test Meeting - Project Review",
            "audio_data": sample_audio,
            "duration": 120.5
        }
        
        response = self.make_request("POST", "/meetings", meeting_data, use_params=True)
        
        if response and response.status_code == 200:
            data = response.json()
            if "id" in data and "title" in data and data["title"] == meeting_data["title"]:
                self.test_meeting_id = data["id"]
                self.log_test("Create Meeting", "PASS", f"Meeting created with ID: {self.test_meeting_id}")
                return True
            else:
                self.log_test("Create Meeting", "FAIL", f"Missing required fields: {data}")
        else:
            self.log_test("Create Meeting", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_get_meetings(self):
        """Test retrieving user's meetings"""
        print("\n=== GET MEETINGS ===")
        
        response = self.make_request("GET", "/meetings")
        
        if response and response.status_code == 200:
            data = response.json()
            if isinstance(data, list) and len(data) > 0:
                meeting = data[0]
                if "id" in meeting and "title" in meeting:
                    self.log_test("Get Meetings", "PASS", f"Retrieved {len(data)} meetings")
                    return True
                else:
                    self.log_test("Get Meetings", "FAIL", f"Meeting missing required fields: {meeting}")
            else:
                self.log_test("Get Meetings", "FAIL", "No meetings returned or invalid format")
        else:
            self.log_test("Get Meetings", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_get_specific_meeting(self):
        """Test retrieving a specific meeting"""
        print("\n=== GET SPECIFIC MEETING ===")
        
        if not self.test_meeting_id:
            self.log_test("Get Specific Meeting", "FAIL", "No test meeting ID available")
            return False
            
        response = self.make_request("GET", f"/meetings/{self.test_meeting_id}")
        
        if response and response.status_code == 200:
            data = response.json()
            if "id" in data and data["id"] == self.test_meeting_id:
                self.log_test("Get Specific Meeting", "PASS", f"Retrieved meeting: {data['title']}")
                return True
            else:
                self.log_test("Get Specific Meeting", "FAIL", f"Meeting ID mismatch: {data}")
        else:
            self.log_test("Get Specific Meeting", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_get_nonexistent_meeting(self):
        """Test retrieving a non-existent meeting"""
        print("\n=== GET NONEXISTENT MEETING ===")
        
        fake_meeting_id = str(uuid.uuid4())
        response = self.make_request("GET", f"/meetings/{fake_meeting_id}")
        
        if response and response.status_code == 404:
            data = response.json()
            if "Meeting not found" in data.get("detail", ""):
                self.log_test("Get Nonexistent Meeting", "PASS", "Correctly returned 404 for non-existent meeting")
                return True
            else:
                self.log_test("Get Nonexistent Meeting", "FAIL", f"Unexpected error message: {data}")
        else:
            self.log_test("Get Nonexistent Meeting", "FAIL", f"Expected 404, got: {response.status_code if response else 'No response'}")
        return False

    def test_process_audio(self):
        """Test AI processing of meeting audio"""
        print("\n=== PROCESS AUDIO (AI) ===")
        
        if not self.test_meeting_id:
            self.log_test("Process Audio", "FAIL", "No test meeting ID available")
            return False
            
        response = self.make_request("POST", f"/meetings/{self.test_meeting_id}/process")
        
        if response and response.status_code == 200:
            data = response.json()
            if "message" in data and "summary" in data:
                self.log_test("Process Audio", "PASS", f"Audio processed successfully: {data['message']}")
                return True
            else:
                self.log_test("Process Audio", "FAIL", f"Missing required fields: {data}")
        else:
            self.log_test("Process Audio", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_translate_summary(self):
        """Test translation of meeting summary"""
        print("\n=== TRANSLATE SUMMARY ===")
        
        if not self.test_meeting_id:
            self.log_test("Translate Summary", "FAIL", "No test meeting ID available")
            return False
            
        translation_data = {
            "target_language": "Spanish",
            "language_code": "es"
        }
        
        response = self.make_request("POST", f"/meetings/{self.test_meeting_id}/translate", translation_data, use_params=True)
        
        if response and response.status_code == 200:
            data = response.json()
            if "message" in data and "translated_text" in data and "language" in data:
                self.log_test("Translate Summary", "PASS", f"Translation completed to {data['language']}")
                return True
            else:
                self.log_test("Translate Summary", "FAIL", f"Missing required fields: {data}")
        else:
            self.log_test("Translate Summary", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_translate_unprocessed_meeting(self):
        """Test translating a meeting that hasn't been processed"""
        print("\n=== TRANSLATE UNPROCESSED MEETING ===")
        
        # Create a new meeting without processing
        sample_audio = base64.b64encode(b"mock_audio_data_for_testing").decode()
        meeting_data = {
            "title": "Unprocessed Test Meeting",
            "audio_data": sample_audio,
            "duration": 60.0
        }
        
        response = self.make_request("POST", "/meetings", meeting_data, use_params=True)
        if not response or response.status_code != 200:
            self.log_test("Translate Unprocessed Meeting", "FAIL", "Could not create test meeting")
            return False
            
        unprocessed_meeting_id = response.json()["id"]
        
        translation_data = {
            "target_language": "French",
            "language_code": "fr"
        }
        
        response = self.make_request("POST", f"/meetings/{unprocessed_meeting_id}/translate", translation_data, use_params=True)
        
        if response and response.status_code == 400:
            data = response.json()
            if "Meeting must be processed first" in data.get("detail", ""):
                self.log_test("Translate Unprocessed Meeting", "PASS", "Correctly rejected translation of unprocessed meeting")
                return True
            else:
                self.log_test("Translate Unprocessed Meeting", "FAIL", f"Unexpected error message: {data}")
        else:
            self.log_test("Translate Unprocessed Meeting", "FAIL", f"Expected 400, got: {response.status_code if response else 'No response'}")
        return False

    def test_delete_meeting(self):
        """Test deleting a meeting"""
        print("\n=== DELETE MEETING ===")
        
        if not self.test_meeting_id:
            self.log_test("Delete Meeting", "FAIL", "No test meeting ID available")
            return False
            
        response = self.make_request("DELETE", f"/meetings/{self.test_meeting_id}")
        
        if response and response.status_code == 200:
            data = response.json()
            if "message" in data and "deleted successfully" in data["message"]:
                self.log_test("Delete Meeting", "PASS", "Meeting deleted successfully")
                return True
            else:
                self.log_test("Delete Meeting", "FAIL", f"Unexpected response: {data}")
        else:
            self.log_test("Delete Meeting", "FAIL", f"Status code: {response.status_code if response else 'No response'}")
        return False

    def test_delete_nonexistent_meeting(self):
        """Test deleting a non-existent meeting"""
        print("\n=== DELETE NONEXISTENT MEETING ===")
        
        fake_meeting_id = str(uuid.uuid4())
        response = self.make_request("DELETE", f"/meetings/{fake_meeting_id}")
        
        if response and response.status_code == 404:
            data = response.json()
            if "Meeting not found" in data.get("detail", ""):
                self.log_test("Delete Nonexistent Meeting", "PASS", "Correctly returned 404 for non-existent meeting")
                return True
            else:
                self.log_test("Delete Nonexistent Meeting", "FAIL", f"Unexpected error message: {data}")
        else:
            self.log_test("Delete Nonexistent Meeting", "FAIL", f"Expected 404, got: {response.status_code if response else 'No response'}")
        return False

    def test_access_other_user_meeting(self):
        """Test accessing another user's meeting (authorization test)"""
        print("\n=== AUTHORIZATION TEST ===")
        
        # This test assumes there might be other meetings in the system
        # We'll try to access a meeting with a fake ID that doesn't belong to our user
        fake_meeting_id = str(uuid.uuid4())
        response = self.make_request("GET", f"/meetings/{fake_meeting_id}")
        
        if response and response.status_code == 404:
            data = response.json()
            if "Meeting not found" in data.get("detail", ""):
                self.log_test("Authorization Test", "PASS", "Correctly blocked access to non-existent/unauthorized meeting")
                return True
            else:
                self.log_test("Authorization Test", "FAIL", f"Unexpected error message: {data}")
        else:
            self.log_test("Authorization Test", "FAIL", f"Expected 404, got: {response.status_code if response else 'No response'}")
        return False

    def run_all_tests(self):
        """Run all backend tests"""
        print("🚀 Starting Meeting Assistant Backend API Tests")
        print(f"Testing against: {self.base_url}")
        
        test_results = []
        
        # Health check
        test_results.append(self.test_health_check())
        
        # Authentication tests
        test_results.append(self.test_user_registration())
        test_results.append(self.test_duplicate_registration())
        test_results.append(self.test_user_login())
        test_results.append(self.test_invalid_login())
        test_results.append(self.test_protected_route())
        test_results.append(self.test_unauthorized_access())
        
        # Meeting management tests
        test_results.append(self.test_create_meeting())
        test_results.append(self.test_get_meetings())
        test_results.append(self.test_get_specific_meeting())
        test_results.append(self.test_get_nonexistent_meeting())
        
        # AI processing tests
        test_results.append(self.test_process_audio())
        
        # Translation tests
        test_results.append(self.test_translate_summary())
        test_results.append(self.test_translate_unprocessed_meeting())
        
        # Cleanup and authorization tests
        test_results.append(self.test_delete_meeting())
        test_results.append(self.test_delete_nonexistent_meeting())
        test_results.append(self.test_access_other_user_meeting())
        
        # Summary
        passed = sum(test_results)
        total = len(test_results)
        
        print(f"\n{'='*50}")
        print(f"🏁 TEST SUMMARY")
        print(f"{'='*50}")
        print(f"✅ Passed: {passed}/{total}")
        print(f"❌ Failed: {total - passed}/{total}")
        print(f"Success Rate: {(passed/total)*100:.1f}%")
        
        if passed == total:
            print("🎉 All tests passed! Backend API is working correctly.")
        else:
            print("⚠️  Some tests failed. Please check the details above.")
            
        return passed == total

if __name__ == "__main__":
    tester = MeetingAssistantTester()
    success = tester.run_all_tests()
    exit(0 if success else 1)