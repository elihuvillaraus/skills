# Installed native interaction verification

Updated: 2026-10-28T21:17:59.100011+00:00

The previously locked desktop became accessible. The installed0.7application was exercised through CUA. No user process or Docker service was stopped, restarted or removed. Review sheets were only inspected and closed.

- **projects_navigation_search — passed**: Opened Projects; impossible query yielded0visible; clearing restored27projects.
- **project_members_inspector — passed**: Selected speechlytics; member table and project CPU/RSS/count inspector appeared.
- **member_keyboard_selection — passed**: Selected Claude PID14497; Down selected PID73292 and inspector switched to matching identity with independent time and own/children labels.
- **docker_search_detail — passed**: Searched atenea-mlops-sidecar; row selection loaded same container, current uptime, CPU/RAM, writable layer and rootfs.
- **docker_stop_review_cancel — passed**: Stop review listed exact ID and10second forced-termination policy; empty confirmation left action disabled; closed without executing.
- **docker_project_ambiguity — passed**: Retirement plan for atenea blocked with Ambiguous project identity. No effects.
- **docker_project_review_cancel — passed**: pdg retirement review listed2containers, retained volumes/images/network; irreversible toggle unchecked and confirm disabled; closed without executing.
- **docker_usage_review — passed**: Usage review showed insufficient observation and no abandonment claim; no action selected.
- **docker_disk_request — passed_partial_data**: Explicit Measure disk transitioned in-progress to partial;63container sizes returned, volume/image usage incomplete and honestly markedpartial.
- **storage_scoped_analysis — passed**: Selected only Docker backing disk; scan complete with1object; no recursive whole-home scan.
- **storage_inspection_not_batch — passed**: Selecting Docker.raw opened allocated/apparent/date/protection inspector; its batch checkbox stayed0 and no recovery action ran.
- **docker_state_filter_selection — unverified**: Opened the native state menu via Alt+Down; effective selection remainedTodos, so Activos filtering is not claimed verified.

## Bug found by actual use

Docker Disk used SI formatting while Storage used binary formatting for the same Docker.raw allocation. The visible readings291.77GB versus271.74GB had differing scales. A failing cross-screen regression reproduced this on identical fixed byte inputs. Docker now delegates to the existing storageBytes formatter, preserving null/zero and all measured bytes. No backend or action logic changed. New target release0.7.1/build9;71Swift tests pass. The earlier322Python tests remain applicable because Python source is unchanged.

## Installed0.7.1 confirmation

The installed signed0.7.1/build9 app opened through CUA. Docker Disk displayed the already cached partial measurement with63containers and Docker backing allocation271.73GB, now using the same binary formatter as Storage. The earlier291.77GB display used SI scaling. Distinct actual sample times can still differ slightly in allocation; the regression compares identical byte inputs exactly. No measurement/action backend changed and no user workload was mutated.
