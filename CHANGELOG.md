# Changelog


## Unreleased

- Fixed `tmgit sync repo` truncating remote default branch names that contain slashes, such as `release/stable`.
- `tmgit sync current` now pulls the checked-out branch from origin and skips detached HEADs.
- `tmgit send -m` now explains how to push existing commits when there are no tracked changes, including when only untracked files are present.

## 0.3.0 - 2026-07-03

- Added a Changelog file
- Introduced the final set of commands to make this fully operational: `sync repo` and `sync current`.
- Fixed handling for errors when script couldn't find the main branch of a repository
- Improved some of the log messages

