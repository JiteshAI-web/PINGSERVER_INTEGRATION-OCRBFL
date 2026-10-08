import os
import io
import logging
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from googleapiclient.errors import HttpError
from dotenv import load_dotenv

load_dotenv()

SCOPES = ['https://www.googleapis.com/auth/drive.file', 'https://www.googleapis.com/auth/drive']

logger = logging.getLogger(__name__)

def get_gdrive_service():
    """Authenticate and return the Google Drive service object using .env credentials."""
    client_id = os.getenv('GOOGLE_CLIENT_ID')
    client_secret = os.getenv('GOOGLE_CLIENT_SECRET')
    refresh_token = os.getenv('GOOGLE_REFRESH_TOKEN')
    
    if not (client_id and client_secret and refresh_token):
        logger.error("❌ Google Drive authentication failed: Missing OAuth credentials in .env")
        return None
        
    try:
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret
        )
        service = build('drive', 'v3', credentials=creds, cache_discovery=False)
        return service
    except Exception as e:
        logger.error(f"❌ Failed to initialize Google Drive service: {e}")
        return None

def get_or_create_folder(service, folder_name, parent_id=None):
    """Find a folder by name, or create it if it doesn't exist."""
    query = f"mimeType='application/vnd.google-apps.folder' and name='{folder_name}' and trashed=false"
    if parent_id:
        query += f" and '{parent_id}' in parents"
        
    try:
        results = service.files().list(q=query, spaces='drive', fields='files(id, name)').execute()
        files = results.get('files', [])
        
        if files:
            return files[0].get('id')
            
        # Folder doesn't exist, create it
        folder_metadata = {
            'name': folder_name,
            'mimeType': 'application/vnd.google-apps.folder'
        }
        if parent_id:
            folder_metadata['parents'] = [parent_id]
            
        folder = service.files().create(body=folder_metadata, fields='id').execute()
        return folder.get('id')
    except HttpError as error:
        logger.error(f"❌ An error occurred interacting with Google Drive API: {error}")
        return None

def upload_pdf_to_gdrive(pdf_bytes, filename, month_name):
    """
    Uploads a PDF to the specified month subfolder in Google Drive.
    """
    service = get_gdrive_service()
    if not service:
        return False
        
    try:
        parent_folder_id = os.getenv('GOOGLE_DRIVE_PARENT_FOLDER_ID')
        base_folder_name = os.getenv('GOOGLE_DRIVE_BASE_FOLDER', 'Bariflo_Justification_Letters_AllMonths')
        
        # 1. Find or create base folder under parent folder
        root_folder_id = get_or_create_folder(service, base_folder_name, parent_folder_id)
        if not root_folder_id:
            logger.error(f"❌ Failed to get or create root '{base_folder_name}' folder.")
            return False
            
        # 2. Find or create the month subfolder inside the base folder
        month_folder_id = get_or_create_folder(service, month_name, root_folder_id)
        if not month_folder_id:
            logger.error(f"❌ Failed to get or create month folder '{month_name}'.")
            return False
            
        # 3. Upload the file
        file_metadata = {
            'name': filename,
            'parents': [month_folder_id]
        }
        
        media = MediaIoBaseUpload(io.BytesIO(pdf_bytes), mimetype='application/pdf', resumable=True)
        file = service.files().create(body=file_metadata, media_body=media, fields='id').execute()
        
        msg = f"✅ Successfully uploaded {filename} to Google Drive (ID: {file.get('id')})"
        print(msg)
        logger.info(msg)
        return True
    except HttpError as error:
        msg = f"❌ An error occurred uploading file to Google Drive: {error}"
        print(msg)
        logger.error(msg)
        return False
    except Exception as e:
        msg = f"❌ Unexpected error during Google Drive upload: {e}"
        print(msg)
        logger.error(msg)
        return False
