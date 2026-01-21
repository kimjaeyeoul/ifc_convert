
import os
import sys
import django
import ifcopenshell

# Django Setup
sys.path.append('d:/DEV/IFC-UP/web')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from ifc_converter.models import ConversionJob

def inspect_element():
    # Get Job #9 explicitly
    try:
        job = ConversionJob.objects.get(pk=9)
    except ConversionJob.DoesNotExist:
        print("Job #9 not found.")
        return

    print(f"Loading IFC file from Job #{job.pk}: {job.output_file.path}")
    model = ifcopenshell.open(job.output_file.path)

    # Target Names
    target_names = ["(B160)", "(A1)"]

    for name_key in target_names:
        print(f"\n=== Searching for '{name_key}' ===")
        found_count = 0
        for p in model.by_type("IfcRoot"):
            if p.Name and name_key in p.Name:
                found_count += 1
                print(f"\n[Match #{found_count}] {p.Name} (ID: {p.id()}, Type: {p.is_a()})")
                
                # Check Children (Downwards)
                child_count = 0
                if hasattr(p, 'IsDecomposedBy'):
                    for rel in p.IsDecomposedBy:
                        for child in rel.RelatedObjects:
                            child_count += 1
                            print(f"  -> Child: {child.Name} ({child.is_a()})")
                if hasattr(p, 'ContainsElements'):
                    for rel in p.ContainsElements:
                        for child in rel.RelatedElements:
                            child_count += 1
                            print(f"  -> Contained: {child.Name} ({child.is_a()})")
                if hasattr(p, 'IsGroupedBy'):
                     for rel in p.IsGroupedBy:
                        for child in rel.RelatedObjects:
                             child_count += 1
                             # IsGroupedBy is usually Child->Group relationship (inverse is HasAssignments?) 
                             # Wait. IsGroupedBy means THIS element IS grouped by a Group.
                             # So IsGroupedBy points to the Group (Parent).
                             print(f"  -> Group Parent: {rel.RelatingGroup.Name}")
                
                if child_count == 0:
                    print("  (No Children found)")

                # Check Parents (Upwards)
                if hasattr(p, 'Decomposes'):
                    for rel in p.Decomposes:
                         print(f"  <- Parent (Decomposes): {rel.RelatingObject.Name} ({rel.RelatingObject.is_a()})")
                
                if hasattr(p, 'ContainedInStructure'):
                     for rel in p.ContainedInStructure:
                         print(f"  <- Parent (Spatial): {rel.RelatingStructure.Name} ({rel.RelatingStructure.is_a()})")
                         
                if hasattr(p, 'HasAssignments'):
                    for rel in p.HasAssignments:
                        if rel.is_a('IfcRelAssignsToGroup'):
                             print(f"  <- Parent (Group): {rel.RelatingGroup.Name} ({rel.RelatingGroup.is_a()})")

if __name__ == '__main__':
    inspect_element()
