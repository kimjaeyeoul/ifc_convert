
import sys
import os
import ifcopenshell

# Add parent directory to path to import src
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.xml_mapper import XMLMapper

# Path to the XML file (adjust if necessary)
XML_PATH = r"d:\DEV\IFC-UP\web\media\uploads\xml\소형샘플_모델_작성_정상_0cLyl2B.xml"

def verify_mapper():
    if not os.path.exists(XML_PATH):
        # Try finding *any* xml in the directory if specific one missing
        xml_dir = os.path.dirname(XML_PATH)
        files = [f for f in os.listdir(xml_dir) if f.endswith('.xml')]
        if not files:
            print("No XML files found to test.")
            return
        xml_path = os.path.join(xml_dir, files[0])
    else:
        xml_path = XML_PATH

    print(f"Testing XML Mapper with: {xml_path}")
    mapper = XMLMapper(xml_path)
    
    if mapper.load_xml():
        print(f"Name Paths Loaded: {len(mapper.tree_paths)}")
        print(f"GUID Paths Loaded: {len(mapper.guid_paths)}")
        
        if mapper.guid_paths:
            print("\nSample GUID Mappings:")
            for i, (guid, path) in enumerate(mapper.guid_paths.items()):
                if i >= 5: break
                print(f"  {guid} -> {path}")
            
            # Check Total Paths
            all_paths = mapper.get_all_paths()
            print(f"\nTotal Skeleton Paths: {len(all_paths)}")
            
            # Verify specific overwritten path
            # (B160) > (A1)
            target_substring = "(B160) 釉붾윮16(怨듬룞A-1) > (A1) 떒吏넗怨(釉붾줉)"
            # Note: Encoding might be tricky, use partial check or rely on count
            # Let's search for "B160" and "A1" in one path
            
            found = False
            for path in all_paths:
                if "(B160)" in path and "(A1)" in path:
                    print(f"FOUND B160 > A1 path: {path}")
                    found = True
                    break
            
            if found:
                print("SUCCESS: Path 'B160 > A1' exists in skeleton.")
            else:
                 print("FAILURE: Path 'B160 > A1' missng from skeleton.")
        else:
            print("WARNING: No GUIDs extracted. Check XML content.")
            
    else:
        print("Failed to load XML.")

if __name__ == "__main__":
    verify_mapper()
