import os
import calendar
from gdrive import get_gdrive_service, get_or_create_folder
from dotenv import load_dotenv

load_dotenv()

def recreate_all_months():
    service = get_gdrive_service()
    if not service:
        print("Failed to authenticate.")
        return
        
    parent_folder_id = os.getenv('GOOGLE_DRIVE_PARENT_FOLDER_ID')
    base_folder_name = os.getenv('GOOGLE_DRIVE_BASE_FOLDER', 'Bariflo_Justification_Letters_AllMonths')
    
    print(f"Finding base folder '{base_folder_name}'...")
    root_folder_id = get_or_create_folder(service, base_folder_name, parent_folder_id)
    
    if not root_folder_id:
        print("Failed to get or create root folder.")
        return
        
    print(f"Deleting old plain-text month folders inside '{base_folder_name}' (if they are empty)...")
    plain_months = [calendar.month_name[i] for i in range(1, 13)]
    
    # List all folders in the base folder
    query = f"'{root_folder_id}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false"
    results = service.files().list(q=query, spaces='drive', fields='files(id, name)').execute()
    files = results.get('files', [])
    
    for f in files:
        if f['name'] in plain_months:
            print(f"  -> Deleting old folder '{f['name']}'...")
            try:
                service.files().delete(fileId=f['id']).execute()
            except Exception as e:
                print(f"    Failed to delete {f['name']}: {e}")
                
    print(f"Creating all 12 sequentially numbered month folders...")
    for i in range(1, 13):
        # Format: "01 - January", "02 - February", etc.
        month_name = f"{i:02d} - {calendar.month_name[i]}"
        print(f"  -> Creating/checking '{month_name}'...")
        get_or_create_folder(service, month_name, root_folder_id)
        
    print("✅ All 12 sequentially numbered month folders have been created successfully!")

if __name__ == "__main__":
    recreate_all_months()
