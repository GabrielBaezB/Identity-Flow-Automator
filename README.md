# Identity-Flow Automator

Identity-Flow Automator is a backend and dashboard system designed to solve manual, repetitive tasks in a Service Desk environment. By leveraging the Microsoft Graph API, it automates common IT Support operations for Microsoft Entra ID and Intune. 

It demonstrates core automation skills, utilizing Docker, Python (FastAPI), Redis for performance caching, and vanilla HTML/JS for a lightweight dashboard interface.

## Table of Contents
- [Why this project?](#why-this-project)
- [Features](#features)
- [Architecture](#architecture)
- [Deployment via Docker](#deployment-via-docker)
- [Azure App Registration Guide](#azure-app-registration-guide)

---

## Why this project?
In an IT Support or Service Desk environment, Level 1 and Level 2 engineers often perform repetitive manual tasks in the Azure Portal or Entra ID interface (e.g., checking user attributes, validating Intune enrollment, manually syncing users to specific security groups). 

These tasks consume valuable time and introduce a high risk of human error. **Identity-Flow Automator** is a programmatic solution to script and automate these interactions, exposing them via a sleek UI Dashboard and an API that can be further integrated with ServiceNow, Jira, or Microsoft Teams webhooks.

## Features
- **Query User Data**: Quickly lookup an Entra ID user account by their email/UPN.
- **Group Synchronization**: Add a user securely to an Entra ID Security Group using their Object ID.
- **Device Validation**: View Intune enrollment status (Compliance, OS Version, Last Sync Time) directly from the dashboard.

## Architecture
1. **Frontend**: Lightweight HTML/CSS/JS served via an Nginx container. Features modern UI design and asynchronously queries the backend.
2. **Backend**: Python 3.11 with FastAPI. Utilizes the "Client Credentials" Flow to authenticate securely with Microsoft Graph API without requiring direct user log-ins on the dashboard.
3. **Caching Layer**: Redis container stores the temporary Azure AD Access Token until it expires, preventing API throttling and rate-limiting from Azure.

## Deployment via Docker

### Requirements
- Docker and Docker Compose installed
- Credentials from Azure App Registration (see next section)

### Steps
1. Clone this repository or open the project folder.
2. In the `docker-compose.yml` file, or in a local `.env` file, populate the environment variables:
   ```yaml
   TENANT_ID=your_tenant_id_here
   CLIENT_ID=your_client_id_here
   CLIENT_SECRET=your_client_secret_here
   ```
3. Run the following command in the root folder to start all services:
   ```bash
   docker-compose up -d --build
   ```
   *Note: By default, the application runs in **Mock Mode** (`MOCK_MODE=True`). This means it will simulate responses so you can test the dashboard and show it in your portfolio without needing real Azure credentials!*

4. Access the Dashboard at:
   - **Frontend UI**: [http://localhost](http://localhost)
   - **Backend API Docs (SwaggerUI)**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## What if I don't have permissions to Register an App?

If you are working in a corporate tenant and don't have the "Application Administrator" role, you have two options:

1. **Use Mock Mode (Portfolio Ready)**: The project is pre-configured to run with `MOCK_MODE=True` in the `docker-compose.yml`. You can spin up the containers, show the UI to interviewers, and the backend will return realistic, simulated data without touching Azure.
2. **Get a Free Developer Tenant**: Microsoft offers a free [Microsoft 365 Developer Program](https://developer.microsoft.com/en-us/microsoft-365/dev-program). You can sign up for free and get your own E5 tenant where **you are the Global Administrator**. You can create fake users, register apps, and test this code with a real Graph API!

---

## Azure App Registration Guide

To allow this application to interact with your Microsoft Entra ID tenant, you must register it as an enterprise application in the Azure Portal.

1. **Navigate to App Registrations**: 
   - Go to the [Microsoft Entra admin center](https://entra.microsoft.com/) -> Identity -> Applications -> App registrations.
   - Click **New registration**.
   
2. **Name the App**: 
   - Give it a name like `Identity-Flow-Automator`. 
   - Keep "Accounts in this organizational directory only" selected. 
   - Click **Register**.

3. **Get Tenant and Client ID**:
   - On the Overview page of your new app, copy the **Application (client) ID** and the **Directory (tenant) ID**. These map to `CLIENT_ID` and `TENANT_ID`.

4. **Create a Client Secret**:
   - Go to **Certificates & secrets** in the left menu.
   - Click **New client secret**, add a description (e.g., "fastapi-backend"), and choose an expiration.
   - Click **Add** and immediately copy the **Value** column of the newly generated secret. This is your `CLIENT_SECRET`. *(Note: You won't be able to see it again!)*

5. **Grant API Permissions**:
   Since the backend is running as a service without interactive user log-in, we need Application Permissions.
   - Go to **API permissions** in the left menu -> Add a permission -> Microsoft APIs -> **Microsoft Graph**.
   - Select **Application permissions**.
   - Search and select the following permissions:
     - `User.Read.All` (To query users)
     - `GroupMember.ReadWrite.All` (To synchronize and update group memberships)
     - `DeviceManagementManagedDevices.Read.All` (To query Intune device status)
   - Click **Add permissions**.
   
6. **Admin Consent**:
   - The permissions you added require an administrator's approval. Click the button **Grant admin consent for [Your Tenant Name]** on the API permissions page and click Yes. This allows the backend to perform actions freely without individual user prompts.

7. **Disable Mock Mode**:
   - In your `.env` file or `docker-compose.yml`, set `MOCK_MODE=False` so the app knows to use your real credentials to talk to the Microsoft Graph.

You are now ready to start using Identity-Flow Automator with real data!
