import os
from gdrive import get_gdrive_service
from dotenv import load_dotenv

load_dotenv()

def debug_folders():
    service = get_gdrive_service()
    if not service:
        print("Failed to authenticate.")
        return
        
    folder_name = "Bariflo_Justification_Letters_AllMonths"
    print(f"Searching for all folders named '{folder_name}' anywhere in Drive...")
    
    query = f"mimeType='application/vnd.google-apps.folder' and name='{folder_name}' and trashed=false"
    results = service.files().list(q=query, spaces='drive', fields='files(id, name, parents)').execute()
    files = results.get('files', [])
    
    if not files:
        print("No folders found with that name.")
    else:
        for file in files:
            print(f"Found folder: {file['name']}")
            print(f"  ID: {file['id']}")
            print(f"  Parents: {file.get('parents', ['unknown'])}")
            
    print("\nParent ID from .env:", os.getenv('GOOGLE_DRIVE_PARENT_FOLDER_ID'))

if __name__ == "__main__":
    debug_folders()
