import ifcopenshell
import ifcopenshell.util.element
import sys

# Configure stdout to use utf-8
sys.stdout.reconfigure(encoding='utf-8')

try:
    input_ifc = r"d:\DEV\IFC-UP\web\media\uploads\input\소형샘플_모델1.ifc"
    print(f"Loading {input_ifc}...")
    model = ifcopenshell.open(input_ifc)

    # Output file
    output_path = r"d:\DEV\IFC-UP\tests\pset_dump.txt"

    with open(output_path, "w", encoding="utf-8") as f:
        # Search IfcGroup (Selection Sets)
        groups = model.by_type("IfcGroup")
        keywords = ["흙쌓기", "흙깎기", "터파기", "되메우기"]
        
        print(f"Searching {len(groups)} IfcGroup entities for keywords: {keywords}...")
        
        found_count = 0
        for group in groups:
            name = getattr(group, "Name", "")
            if name and any(k in name for k in keywords):
                f.write(f"\nMatch Found! Group: {group.GlobalId}, Name: {name}, Type: {group.is_a()}\n")
                
                # Check assigned objects
                if hasattr(group, "IsGroupedBy"):
                    for rel in group.IsGroupedBy:
                        for obj in rel.RelatedObjects:
                             f.write(f"  - Contains: {obj.Name} ({obj.is_a()})\n")
                
                found_count += 1
                if found_count >= 10:
                    break
        
        if found_count == 0:
             f.write("No IfcGroup found matching keywords.\n")

    print(f"Dump saved to {output_path}")

except Exception as e:
    print(f"Error: {e}")
