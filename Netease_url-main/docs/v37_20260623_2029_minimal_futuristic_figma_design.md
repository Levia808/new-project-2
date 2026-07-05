# v37 20260623 2029 Minimal Futuristic Figma Design

## Figma File

- File: https://www.figma.com/design/n8zBrQBytTqKdXDUNSMUnN
- Name: `v37_20260623_2029 Minimal Futuristic Music App`
- Status: file created, canvas write blocked by Figma tool approval layer.

## Current Blocker

The Figma write call was rejected before execution:

```text
Automatic approval review failed: unexpected status 404 Not Found:
当前号池不支持模型 gpt-5.4-mini，请更换模型
```

This is not a design-script syntax error and no canvas nodes were written. The safe next step is to retry the Figma write after the tool approval/model configuration is fixed.

## Direction

Create a mainstream streaming-music desktop app concept in a more minimal futuristic style. The design should preserve familiar streaming platform structure while removing decorative clutter:

- Left navigation rail for home, search, library, albums, downloads.
- Center content for search, current rotation, recommendation cards, and recent tracks.
- Right panel for queue and live lyrics.
- Bottom playback deck with now-playing metadata, compact transport controls, progress, and secondary utilities.
- Compact mobile reference frame for responsive translation.

## Visual System

Use the requested dark bronze palette as the formal design system. The interface should still read as minimal futuristic, but the mood shifts from cold neon to restrained, premium, dark material:

| Token | Name | HEX | RGB | CMYK | Usage |
| --- | --- | --- | --- | --- | --- |
| `--color-bg` | CHINESE BLACK / 中式黑 | `#0C1519` | `12, 21, 25` | `52%, 16%, 0%, 90%` | App shell, main background, deepest surfaces |
| `--color-surface` | DARK JUNGLE GREEN / 深丛林绿 | `#162127` | `22, 33, 39` | `44%, 15%, 0%, 85%` | Sidebar, panels, queue surface, bottom player |
| `--color-muted-surface` | JET / 炭灰褐 | `#3A3534` | `58, 53, 52` | `0%, 8%, 10%, 77%` | Secondary cards, inactive controls, separators with opacity |
| `--color-warm-active` | COFFEE / 咖啡棕 | `#724B39` | `114, 75, 57` | `0%, 34%, 50%, 55%` | Active nav background, hover states, album artwork depth |
| `--color-accent` | ANTIQUE BRASS / 古铜浅金 | `#CF9D7B` | `207, 157, 123` | `0%, 24%, 41%, 19%` | Progress, play state, active text, focus ring, key metadata |

- Typography: system stack compatible with the project, prioritizing `SF Pro Text`, `Segoe UI`, `PingFang SC`, `Microsoft YaHei`, fallback sans-serif.
- Radius: 8 to 14 px for app cards; fully round only for transport controls.
- Lines: 1 px hairlines with low opacity instead of heavy borders.
- Motion implication: subtle brass glow and progress movement, no heavy neon, no busy cyberpunk decoration.

## Desktop Frame

Target frame: `1440 x 960`.

Sections:

1. App Shell
   - Rounded frameless dark desktop surface.
   - Right-top window controls, compact and separated from search.
   - Subtle antique-brass ambient glow at top-right.

2. Left Navigation
   - Width `236`.
   - Brand: `Netease Future`.
   - Navigation items: `Home`, `Search`, `Library`, `Albums`, `Downloads`.
   - Active item: antique-brass dot plus coffee-brown active pill.

3. Top Search
   - Center command field, width around `520`, height `46`.
   - Placeholder: `Search songs, albums, artists`.
   - No oversized hero search copy.

4. Main Content
   - Eyebrow: `NOW IN ROTATION`.
   - Title: `A quieter way to listen.`
   - Body copy describes content-first music surface.
   - Album-art object: gradient square with orbital ring treatment.
   - Three feature cards: `Made For You`, `New Releases`, `Spatial Audio`.
   - Recent track rows with number, title, artist, duration.

5. Right Queue
   - Heading: `Up next`.
   - Queue rows with small square covers.
   - Live lyrics capsule with current line highlighted in antique brass.

6. Bottom Player
   - Left: album cover, title, artist.
   - Center: previous, play, next.
   - Right/center stretch: progress rail and time labels.
   - Play button uses antique brass on Chinese black; progress uses antique brass signal.

## Compact Frame

Target frame: `390 x 844`.

Sections:

- Header: `Netease Future`.
- Search field.
- Large album-art square.
- Track title and artist.
- Progress rail.
- Three transport controls.
- Bottom `Up next` queue capsule.

## Implementation Notes For Later Figma Write

When Figma write is available again:

1. Use the existing file key: `n8zBrQBytTqKdXDUNSMUnN`.
2. Create two top-level frames:
   - `Desktop / Minimal Futuristic Streaming App`
   - `Compact / Minimal Futuristic Music App`
3. Use native Figma frames, rectangles, ellipses, and text.
4. Load fonts before writing text.
5. Keep all colors in Figma 0-1 RGB range.
6. Return all created node IDs from the write call.
7. Capture a screenshot after creation to verify there is no overlap or clipped text.

## Recovery Options

- Fix the Figma MCP approval/model configuration, then retry writing the prepared design to the created Figma file.
- Provide an editable Figma file with edit permission, then write the design into that file instead of a newly created file.
- If Figma writing remains unavailable, generate a local HTML design mockup in `docs` as a non-Figma fallback in a separate version.
