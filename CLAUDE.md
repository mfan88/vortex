# Vortex

Two native apps for Jellyfin 12+, with Seerr requests. Playback quality and stability outrank everything else.

- `apple/`: Swift, SwiftUI. iOS 17.4+, macOS 14.4+ (a real Mac target).
- `android-tv/`: Kotlin, Compose for TV, Media3. API 24+. Reference device: Xiaomi TV Box S 3rd gen (2 GB RAM, stereo speaker).
- `spec/`: written behaviour rules both apps follow. No shared runtime code.
- The architecture plan, Figma files and commit email are listed in the Claude project instructions. This repository is public, so keep those links, server addresses and tokens out of it.

## Architecture rules

1. Only the playback session talks to the video engine, reports progress to Jellyfin, and stops transcodes. Screens send it commands and render its state.
2. The video engine sits behind an interface. AetherEngine and Media3 versions are pinned exactly and change only in their own PR, after the playback test matrix passes.
3. Seerr can fail without affecting video. Its admin API key never enters an app.
4. Don't copy code from GPL projects (jellyfin-androidtv, jellyfin-androidx-media). Reading them to understand behaviour is fine.

## Git

- Author every commit as Marcus Fan, with the email from the project instructions. Check `git config user.name` and `user.email` before the first commit.
- Branch from `main` as `feature/poo-123-short-name` or `fix/poo-123-short-name`. Leave out the number when there is no issue.
- Commit each working step separately, so any one can be reverted alone.
- Merge with a merge commit, never a squash, so those steps survive on `main`.
- One PR per Linear issue, covering one specialized portion. If the work outgrows that, ship the finished part and report the rest as a new issue.
- Agents push, open PRs and merge without asking, except for UI changes.

## UI changes need Marcus's approval

A UI change is anything a user would see or navigate differently: layout, colour, type, motion, wording, focus order, controls. Wiring data into an already approved design is not one.

- The approved design comes first, then the code. A PR with an unapproved UI change stays a draft and is not merged.
- Large change (new screen, new component, new flow): the Figma design file. Small change: a storyboard Artifact.
- Decisions go in the Figma design spec.

## Delegating (main session only)

Do a task yourself when it takes a few tool calls. Otherwise use the cheapest agent that fits:

| Agent | Use for |
|---|---|
| `scout` | Finding code, reading docs, condensing long logs |
| `tracker` | Creating, updating and deleting Linear issues |
| `test-runner` | Builds, tests, lint |
| `apple-engineer` | Swift outside the playback session |
| `tv-engineer` | Kotlin outside the playback session |
| `playback-engineer` | Playback session, engine, format detection, fallback, progress reports, on either platform |
| `designer` | Figma, storyboards, design spec |
| `reviewer` | PR review before merge |

- Per issue: designer and approval if it changes UI, then one engineer, then reviewer, then merge, then tracker to delete the finished issue.
- Finished Linear issues are deleted, not moved to Done. This covers only issues in this app's Linear project, and only once the work is merged or otherwise complete.
- Run the Apple and TV engineers in parallel only on separate issues.
- Put any plan or Figma link an agent needs in its brief.
- A brief names the issue, the goal, the files or folder, the design node if any, and what done means. Link to sources instead of pasting them.
- Skip the reviewer for changes to docs, comments or CI labels. For playback PRs, launch it with `model: opus`.
- If an engineer fails the same problem twice, relaunch it once with `model: opus`. If that fails, stop and tell Marcus what is blocking.
