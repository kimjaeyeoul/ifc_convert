import sys
import os
import ifcopenshell
import ifcopenshell.api
import logging

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ifc_restructure import IFCRestructure
from src.tree_builder import WBSTreeBuilder

logging.basicConfig(level=logging.INFO)

def create_dummy_model():
    model = ifcopenshell.file()
    project = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="My Project")
    return model

def test_hierarchy_creation():
    print("=== Testing Hierarchy Creation ===")
    
    # 1. Prepare dummy data
    wbs_data = [
        {"guid": "1", "name": "Obj1", "wbs_path": "RootFolder > SubFolder A > LeafFolder 1"},
        {"guid": "2", "name": "Obj2", "wbs_path": "RootFolder > SubFolder A > LeafFolder 2"},
        {"guid": "3", "name": "Obj3", "wbs_path": "RootFolder > SubFolder B"},
    ]
    
    # 2. Build Tree
    print("Building WBS Tree...")
    builder = WBSTreeBuilder(delimiter=" > ")
    tree_root = builder.build_tree(wbs_data)
    builder.print_tree()
    
    # 3. Restructure IFC
    print("\nRestructuring IFC...")
    model = create_dummy_model()
    restructure = IFCRestructure(model)
    
    # Mock guid map since we don't have real objects in the empty model
    # We only test spatial structure creation here, not object assignment
    restructure.create_spatial_hierarchy(tree_root)
    
    # 4. Inspect Resulting Hierarchy
    print("\nInspecting IFC Hierarchy:")
    project = model.by_type("IfcProject")[0]
    
    def print_hierarchy(element, level=0):
        indent = "  " * level
        print(f"{indent}- [{element.is_a()}] {element.Name}")
        
        if hasattr(element, "IsDecomposedBy"):
            for rel in element.IsDecomposedBy:
                for child in rel.RelatedObjects:
                    print_hierarchy(child, level + 1)
                    
    print_hierarchy(project)
    
    # Verify specific nodes exist
    storeys = model.by_type("IfcBuildingStorey")
    storey_names = [s.Name for s in storeys]
    print(f"\nCreated Storeys: {storey_names}")
    
    assert "RootFolder" in storey_names
    assert "SubFolder A" in storey_names
    assert "LeafFolder 1" in storey_names

if __name__ == "__main__":
    test_hierarchy_creation()
