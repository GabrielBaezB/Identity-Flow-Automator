from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx
import os
import urllib.parse
import redis.asyncio as redis
from typing import List, Optional

app = FastAPI(
    title="Identity-Flow Automator",
    description="Read-Only diagnostic dashboard for Azure AD & Intune",
    version="1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

TENANT_ID = os.getenv("TENANT_ID", "your_tenant_id")
CLIENT_ID = os.getenv("CLIENT_ID", "your_client_id")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "your_client_secret")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
MOCK_MODE = os.getenv("MOCK_MODE", "True").lower() == "true"

redis_client = redis.from_url(REDIS_URL, decode_responses=True)

async def get_graph_token() -> str:
    cached_token = await redis_client.get("graph_token")
    if cached_token:
        return cached_token

    url = f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token"
    data = {
        "client_id": CLIENT_ID,
        "scope": "https://graph.microsoft.com/.default",
        "client_secret": CLIENT_SECRET,
        "grant_type": "client_credentials"
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(url, data=data)
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to acquire token from Azure AD")
        
        token_data = response.json()
        token = token_data.get("access_token")
        expires_in = token_data.get("expires_in", 3599)
        await redis_client.setex("graph_token", expires_in - 60, token)
        return token

@app.get("/api/users")
async def get_all_users():
    """
    List up to 50 users from the directory for the main table.
    """
    if MOCK_MODE:
        return [
            {"id": "a1b2", "displayName": "Gabriel Baez (Demo)", "userPrincipalName": "gabriel@demo.com", "jobTitle": "IT Engineer", "department": "IT Support"},
            {"id": "c3d4", "displayName": "Jane Doe (Demo)", "userPrincipalName": "jane@demo.com", "jobTitle": "HR Manager", "department": "Human Resources"},
            {"id": "e5f6", "displayName": "John Smith (Demo)", "userPrincipalName": "john.smith@demo.com", "jobTitle": "Developer", "department": "Engineering"}
        ]

    token = await get_graph_token()
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient() as client:
        url = "https://graph.microsoft.com/v1.0/users?$select=id,displayName,userPrincipalName,jobTitle,department,accountEnabled&$top=50"
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        return response.json().get("value", [])

@app.get("/api/users/{email}")
async def get_user_by_email(email: str):
    """
    Get detailed breakdown of a specific user.
    """
    if MOCK_MODE:
        return {
            "id": "a1b2c3d4-e5f6-7890-abcd-123456789012",
            "displayName": email.split("@")[0].replace(".", " ").title(),
            "userPrincipalName": email,
            "jobTitle": "IT Support Engineer",
            "department": "IT Operations",
            "accountEnabled": True
        }

    token = await get_graph_token()
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient() as client:
        encoded_email = urllib.parse.quote(email)
        url = f"https://graph.microsoft.com/v1.0/users/{encoded_email}?$select=id,displayName,userPrincipalName,jobTitle,department,accountEnabled"
        response = await client.get(url, headers=headers)
        
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="User not found")
        response.raise_for_status()
        return response.json()

@app.get("/api/users/{email}/groups")
async def get_user_groups(email: str):
    """
    Get all security and M365 groups the user is a member of.
    """
    if MOCK_MODE:
        return [
            {"id": "g1", "displayName": "IT Admins", "description": "Admin privileges"},
            {"id": "g2", "displayName": "All Employees", "description": "General corporate group"}
        ]
        
    token = await get_graph_token()
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient() as client:
        encoded_email = urllib.parse.quote(email)
        url = f"https://graph.microsoft.com/v1.0/users/{encoded_email}/memberOf?$select=id,displayName,description"
        response = await client.get(url, headers=headers)
        
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="User not found")
        if response.status_code == 403:
            return []  # Graceful fallback: lacking permissions to read groups
        response.raise_for_status()
        
        groups = response.json().get("value", [])
        # Filter to only show group objects (not administrative units or directory roles)
        return [g for g in groups if g.get("@odata.type") == "#microsoft.graph.group"]

@app.get("/api/devices/{email}")
async def get_device_enrollment_status(email: str):
    """
    Retrieve all Intune managed devices associated with a specific user.
    """
    if MOCK_MODE:
        return [
            {
                "deviceName": f"{email.split('@')[0].upper()}-LPT",
                "operatingSystem": "Windows",
                "osVersion": "10.0.19045.3324",
                "isCompliant": True,
                "enrollmentState": "enrolled",
                "lastSyncDateTime": "2023-10-27T14:32:00Z"
            }
        ]

    token = await get_graph_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    async with httpx.AsyncClient() as client:
        encoded_email = urllib.parse.quote(email)
        url = f"https://graph.microsoft.com/v1.0/users/{encoded_email}/managedDevices"
        response = await client.get(url, headers=headers)
        
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="User not found")
        if response.status_code == 403:
            return []  # Graceful fallback: lacking permissions to read devices
        response.raise_for_status()
        
        devices = response.json().get("value", [])
        
        result = []
        for d in devices:
            result.append({
                "deviceName": d.get("deviceName"),
                "operatingSystem": d.get("operatingSystem"),
                "osVersion": d.get("osVersion"),
                "isCompliant": d.get("isCompliant"),
                "enrollmentState": d.get("enrollmentState"),
                "lastSyncDateTime": d.get("lastSyncDateTime")
            })
            
        return result
