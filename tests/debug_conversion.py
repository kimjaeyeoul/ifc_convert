import sys
import os
import ifcopenshell
import logging

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.analyzer import IFCAnalyzer
from src.xml_mapper import XMLMapper
from src.tree_builder import WBSTreeBuilder
from src.ifc_restructure import IFCRestructure

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def debug_conversion():
    input_ifc = r"d:\DEV\IFC-UP\web\media\uploads\input\소형샘플_모델1.ifc"
    input_xml = r"d:\DEV\IFC-UP\web\media\uploads\xml\소형샘플_모델_작성_정상.xml"
    output_ifc = r"d:\DEV\IFC-UP\tests\debug_output.ifc"
    
    print(f"=== Starting Debug Conversion ===")
    print(f"Input IFC: {input_ifc}")
    print(f"Input XML: {input_xml}")
    
    if not os.path.exists(input_ifc):
        print("Error: Input IFC not found")
        return
    
    # 1. Analyze IFC
    print("\n[1] Analyzing IFC...")
    analyzer = IFCAnalyzer(input_ifc)
    model = analyzer.load_ifc()
    wbs_data = analyzer.extract_wbs_data()
    print(f"  - Extracted {len(wbs_data)} objects")
    
    # 1.5 CSV Name Mapping
    csv_file = r"d:\DEV\IFC-UP\web\media\uploads\csv\소형샘플_모델_작성_정상.csv"
    if os.path.exists(csv_file):
        print("\n[1.5] Mapping Names from CSV...")
        from src.csv_mapper import CSVMapper
        csv_mapper = CSVMapper(csv_file)
        df = csv_mapper.load_csv()
        
        # Normalize columns (remove newlines)
        df.columns = [c.replace('\n', ' ').strip() for c in df.columns]
        print(f"  - Columns: {list(df.columns)}")
        
        # Find GUID and Name columns
        guid_col = next((c for c in df.columns if "GUID" in c), None)
        name_col = next((c for c in df.columns if "이름" in c and "재질" not in c), None) # Avoid Material Name
        
        if guid_col and name_col:
            print(f"  - Using GUID col: '{guid_col}', Name col: '{name_col}'")
            count = 0
            guid_map = dict(zip(df[guid_col], df[name_col]))
            
            for item in wbs_data:
                g = item['guid']
                if g in guid_map:
                    new_name = str(guid_map[g])
                    if new_name and new_name != "nan":
                        item['name'] = new_name
                        count += 1
            print(f"  - Updated names for {count} objects")
        else:
            print("  - Could not identify GUID/Name columns")

    # 2. Map XML
    print("\n[2] Mapping XML...")
    xml_mapper = XMLMapper(input_xml)
    wbs_data = xml_mapper.map_to_ifc(wbs_data)
    
    mapped_count = sum(1 for item in wbs_data if item["wbs_path"])
    print(f"  - Mapped objects: {mapped_count}/{len(wbs_data)}")
    
    if mapped_count == 0:
        print("  WARNING: No objects mapped! Hierarchy will be empty.")
        # Debug why
        print("  Sample objects vs XML paths:")
        xml_mapper.load_xml()
        xml_samples = list(xml_mapper.tree_paths.keys())[:5]
        obj_samples = [item['name'] for item in wbs_data[:5]]
        print(f"    XML Keys (Leafs): {xml_samples}")
        print(f"    Object Names: {obj_samples}")

    # 3. Build Tree
    # XML 구조(스켈레톤) 추출
    skeleton_paths = []
    if input_xml:
        try:
            skeleton_paths = xml_mapper.get_all_paths()
            print(f"Skeleton paths extracted: {len(skeleton_paths)}")
        except Exception as e:
            print(f"Skeleton extraction failed: {e}")

    print("\n[3] Building Tree...")
    tree_builder = WBSTreeBuilder(delimiter='>')
    # 스켈레톤 경로 전달
    tree_root = tree_builder.build_tree(wbs_data, skeleton_paths=skeleton_paths)
    
    # 4. Restructure
    print("\n[4] Restructuring...")
    restructure = IFCRestructure(model)
    restructure.create_spatial_hierarchy(tree_root)
    # restructure.reassign_objects(tree_root) # Optional for structure check
    
    # 5. Check Output Building Name
    print("\n[5] Checking Resulting Hierarchy...")
    buildings = model.by_type("IfcBuilding")
    for b in buildings:
        print(f"  - Building Name: '{b.Name}' (Expect 'WBS Structure')")
        
        # Check direct children
        children = []
        if hasattr(b, "IsDecomposedBy"):
            for rel in b.IsDecomposedBy:
                children.extend(rel.RelatedObjects)
        
        print(f"    - Direct Children ({len(children)}): {[c.Name for c in children]}")
        
    model.write(output_ifc)
    print(f"\nSaved debug output to {output_ifc}")

if __name__ == "__main__":
    debug_conversion()
