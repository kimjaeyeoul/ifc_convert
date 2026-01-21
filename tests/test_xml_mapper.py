import sys
import os
import logging

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.xml_mapper import XMLMapper

logging.basicConfig(level=logging.INFO)

def test_xml_parsing():
    xml_path = r"d:\DEV\IFC-UP\web\media\uploads\소형샘플_모델 작성_정상.xml"
    
    print(f"Testing XML Mapper with: {xml_path}")
    
    mapper = XMLMapper(xml_path)
    success = mapper.load_xml()
    
    if not success:
        print("Failed to load XML")
        return
    
    print(f"Loaded {len(mapper.tree_paths)} paths")
    
    # Print some sample paths
    count = 0
    for name, path in mapper.tree_paths.items():
        print(f"  {name} -> {path}")
        count += 1
        if count > 5:
            break
            
    # Test mapping
    wbs_data = [
        {"guid": "1", "name": "(A7) 단지토공(블록)-흙쌓기", "wbs_path": None},
        {"guid": "2", "name": "NonExistentObject", "wbs_path": None},
        {"guid": "3", "name": "(A3) 단지토공(블록)-흙깎기", "wbs_path": None}
    ]
    
    mapped_data = mapper.map_to_ifc(wbs_data)
    
    print("\nMapping Results:")
    for item in mapped_data:
        print(f"  {item['name']} -> {item['wbs_path']}")

if __name__ == "__main__":
    test_xml_parsing()
