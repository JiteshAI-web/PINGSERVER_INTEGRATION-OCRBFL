import os
import calendar
from gdrive import get_gdrive_service, get_or_create_folder
from dotenv import load_dotenv

load_dotenv()

def create_all_months():
    service = get_gdrive_service()
    if not service:
        print("Failed to authenticate.")
        return
        
    parent_folder_id = os.getenv('GOOGLE_DRIVE_PARENT_FOLDER_ID')
    base_folder_name = os.getenv('GOOGLE_DRIVE_BASE_FOLDER', 'Bariflo_Justification_Letters_AllMonths')
    
    print(f"Finding/Creating base folder '{base_folder_name}'...")
    root_folder_id = get_or_create_folder(service, base_folder_name, parent_folder_id)
    
    if not root_folder_id:
        print("Failed to get or create root folder.")
        return
        
    months = [calendar.month_name[i] for i in range(1, 13)]
    print(f"Creating all 12 month folders inside '{base_folder_name}'...")
    
    for month in months:
        print(f"  -> Creating/checking '{month}'...")
        get_or_create_folder(service, month, root_folder_id)
        
    print("✅ All 12 month folders have been created successfully!")

if __name__ == "__main__":
    create_all_months()
