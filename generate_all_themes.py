#!/usr/bin/env python
"""
Generate map posters in all available themes.
Usage: python generate_all_themes.py -c "City" -C "Country" [options]
"""

import argparse
import subprocess
import sys
import os

THEMES_DIR = "themes"


def get_themes():
    """Get all available theme names, excluding test themes."""
    themes = []
    for file in sorted(os.listdir(THEMES_DIR)):
        if file.endswith('.json'):
            name = file[:-5]
            # Skip test themes
            if 'test' not in name.lower():
                themes.append(name)
    return themes


def main():
    parser = argparse.ArgumentParser(
        description="Generate map posters in all available themes"
    )
    parser.add_argument('--city', '-c', type=str, required=True, help='City name')
    parser.add_argument('--country', '-C', type=str, required=True, help='Country name')
    parser.add_argument('--distance', '-d', type=int, default=15000, help='Map radius in meters')
    parser.add_argument('--suburbs', '-s', action='store_true', help='Enable suburb boundaries')
    parser.add_argument('--suburb-labels-only', action='store_true', help='Show suburb labels without borders')
    parser.add_argument('--min-suburb-area', type=float, default=0.0, help='Minimum suburb area for labels')
    parser.add_argument('--admin-level', type=int, default=None, help='Override OSM admin_level')

    args = parser.parse_args()
    themes = get_themes()

    print(f"Generating {len(themes)} posters for {args.city}, {args.country}")
    print(f"Themes: {', '.join(themes)}")
    print("=" * 60)

    for i, theme in enumerate(themes, 1):
        print(f"\n[{i}/{len(themes)}] Generating with theme: {theme}")
        print("-" * 40)

        cmd = [
            sys.executable, "create_map_poster.py",
            "-c", args.city,
            "-C", args.country,
            "-t", theme,
            "-d", str(args.distance),
        ]

        if args.suburbs:
            cmd.append("--suburbs")
        if args.suburb_labels_only:
            cmd.append("--suburb-labels-only")
        if args.min_suburb_area > 0:
            cmd.extend(["--min-suburb-area", str(args.min_suburb_area)])
        if args.admin_level:
            cmd.extend(["--admin-level", str(args.admin_level)])

        result = subprocess.run(cmd)

        if result.returncode != 0:
            print(f"Warning: Failed to generate {theme} theme")

    print("\n" + "=" * 60)
    print(f"Done! Generated {len(themes)} posters in posters/")


if __name__ == "__main__":
    main()
