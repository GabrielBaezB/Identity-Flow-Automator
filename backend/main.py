from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx
import os
import redis.asyncio as redis
from typing import List, Optional

app = FastAPI(
    title="Identity-Flow Automator",
    description="Backend API for Microsoft Entra ID and Intune automation",
    version="1.0.0"
)

# Enable CORS for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TENANT_ID = os.getenv("TENANT_ID", "your_tenant_id")
CLIENT_ID = os.getenv("CLIENT_ID", "your_client_id")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "your_client_secret")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
MOCK_MODE = os.getenv("MOCK_MODE", "True").lower() == "true"

# Redis configuration for token caching
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

async def get_graph_token() -> str:
    """
    Acquires an access token for Microsoft Graph API using Client Credentials flow.
    Caches the token in Redis to prevent rate limiting.
    """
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
        # Cache the token slightly before it expires (default is 1 hour = 3600 seconds)
        expires_in = token_data.get("expires_in", 3599)
        await redis_client.setex("graph_token", expires_in - 60, token)
        
        return token

@app.get("/api/users/{email}")
async def get_user_by_email(email: str):
    """
    Look up a user in Entra ID by their email (User Principal Name).
    """
    if MOCK_MODE:
        if email == "notfound@company.com":
            raise HTTPException(status_code=404, detail="User not found")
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
        url = f"https://graph.microsoft.com/v1.0/users/{email}?$select=id,displayName,userPrincipalName,jobTitle,department,accountEnabled"
        response = await client.get(url, headers=headers)
        
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="User not found")
        response.raise_for_status()
        
        return response.json()


class GroupSyncRequest(BaseModel):
    user_id: str
    group_id: str

@app.post("/api/groups/sync")
async def sync_user_to_group(request: GroupSyncRequest):
    """
    Adds a user to a specific Microsoft Entra ID Security Group.
    """
    if MOCK_MODE:
        return {"status": "success", "message": f"User {request.user_id} successfully added to group {request.group_id} (MOCK MODE)."}

    token = await get_graph_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    async with httpx.AsyncClient() as client:
        url = f"https://graph.microsoft.com/v1.0/groups/{request.group_id}/members/$ref"
        data = {
            "@odata.id": f"https://graph.microsoft.com/v1.0/directoryObjects/{request.user_id}"
        }
        response = await client.post(url, headers=headers, json=data)
        
        if response.status_code in (204, 201):
            return {"status": "success", "message": "User successfully added to the group."}
        
        # If the user is already in the group, Graph API returns a 400 with a specific error message
        if response.status_code == 400 and "already exist" in response.text:
            return {"status": "success", "message": "User is already a member of this group."}
        
        raise HTTPException(status_code=response.status_code, detail=response.text)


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
        # endpoint for managed devices of a user
        url = f"https://graph.microsoft.com/v1.0/users/{email}/managedDevices"
        response = await client.get(url, headers=headers)
        
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="User not found")
        response.raise_for_status()
        
        devices = response.json().get("value", [])
        
        # Map helpful fields for the frontend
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
