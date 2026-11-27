"""Rebuild the selected Kunming panels, with optional map annotations."""
import emission_maps_2d
import geographic_scenes
import kunming


if __name__ == "__main__":
    mode = geographic_scenes.annotation_option()
    kunming.main()
    emission_maps_2d.main()
    geographic_scenes.main(mode)
    print(f"Rendered {11 if mode == 'both' else 9} SVGs to {kunming.OUTPUT_DIR}")
