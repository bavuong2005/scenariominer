# ScenarioMiner — Workspace design system

Playback speed uses a three-segment pill (0.5× / 1× / 2×), matching the camera layout control. Equal-width segments share one sliding selection background; preserve visible keyboard focus and pressed semantics. Disable transitions under reduced motion. This is presentation only; playback timing and synchronization stay unchanged.

## Direction

Use **Minimalism & Swiss Style** as the UI/UX Pro Max foundation: a disciplined grid, concise labels, and clear type hierarchy for a data-heavy ADAS workspace. Since 2026-12-04 the light theme follows direction C, **Phòng đo** (measurement lab), chosen from three compared directions: warm-neutral white, a technical teal for actions, softer corners, and a sidebar that blends into the canvas. It is easy on the eyes for long review sessions and renders Vietnamese well. Keep semantic success/attention/error colors. This is an operational tool, so use split workspaces and dense tables; the generated “Hero + Features + CTA” landing-page pattern does not fit these task screens.

## Visual tokens

| Token | Value | Use |
|---|---|---|
| Canvas | `#f7f7f5` | Workspace background (warm neutral) |
| Surface | `#ffffff` | Panels, tables, media frames |
| Sidebar | `#ffffff` with a right rule (since 2026-12-06) | Stands apart from the canvas; items 14 px medium ink with 20 px icons, hover teal-soft, active item solid teal `#0f7c80` with white text and icon in both themes (dark mode keeps the navy rail) |
| Ink | `#1a1f24` | Main text |
| Muted text | `#626b73` | Secondary labels and supporting copy |
| Quiet text | `#646d75` | Small step labels on light surfaces; meets text contrast on white and workspace canvas |
| Border | `#e5e5e0` | Panel and control boundaries |
| Action teal | `#0f7c80` (hover/text `#0b5e61`, soft `#e8f4f4`) | Primary actions, active navigation, focus. CSS keeps the `--blue*` variable names for this role |
| Success | `#147b56` on `#e6f5ee` | Passed, approved, completed |
| Attention | `#8a5a0b` on `#fff3dc` | Mock and caution states |
| Error | `#b43342` on `#fff0f1` | Failed and rejected states |

Use locally bundled Be Vietnam Pro (`--font-ui`, weights 400–700, Vietnamese subset) for interface copy and headings, and JetBrains Mono (`--font-mono`) for IDs, measurements and playback time, with system fallbacks. Headings stop at weight 700. Use 9–14 px corner radii (controls 9–10 px, panels 12–14 px; `--radius` 12 px), a single light elevation for panels, and tabular numerals for times, counts and speeds. Avoid gradients and color-only status meaning. Keep motion subtle and preserve visible status feedback when reduced motion is enabled.

## Direction C layout (2026-12-04)

The whole app is one measurement bench: warm-neutral canvas, white **trays** that hold one job each, and readouts for every measured value.

- **Shell.** Sidebar and topbar sit on the canvas with no rule between them and the content. Nav groups use sentence case (“Không gian làm việc”). The topbar shows the account as name over role, never run together.
- **Page header.** Title and its info tip on the left; the page's context (run picker, counts, status) on the right of the same row. No white header band and no second context strip.
- **Trays.** Top-level sections are white trays (`--surface`, 1 px `--line`, radius 14 px) on the canvas with 16 px gutters and 24 px page padding. Only floating things (menus, toasts, the selected nav item) get a shadow. Nested groups inside a tray use separators or the subtle surface, not another bordered card.
- **Readouts.** A measured value is a small muted label above a JetBrains Mono value with tabular numerals and its unit. Missing values read “Chưa có …” in the UI face, muted, never in mono.
- **Labels.** Sentence case everywhere: no tracked uppercase eyebrows or table headers. Table headers are 12 px muted medium.
- **Risk scale** stays the one colorful system; teal is for actions, selection and focus only.
- **Marks.** The brand mark (2026-12-06) is an S-shaped road on a 36 px teal tile: a white road, a dashed teal centre line, and an amber `#f2b544` dot where the road starts, standing for the event found in the log. Each scenario type has its own stroke glyph (`TypeGlyph.tsx`: cut-in path, braking car at a stop line, pedestrian on a crossing), drawn in `currentColor` and shown wherever a type is named (queue, stage title, library, report bars, Nạp log type checks). No generic icon set.
- **2D replay** is a dark evidence frame in both themes: asphalt road, solid edge lines, dashed lane lines, a metre ruler relative to ego (tick every 5 m, label every 10 m), and a small HUD naming the source with amber flags for ego minh họa or curved roads. Colors: ego `#3ccf8e`, car `#ff9248`, pedestrian `#ff5c9a`.
- **Words.** Tags show plain Vietnamese labels (“Ego minh họa”, “Chen từ trái”, city names title-cased), slug in the tooltip; conflict tags use the risk red. Avoid middle-dot meta strings for prose; write a sentence instead. Badges only where they carry state the user acts on.
- **Screens.** Nạp log: form tray and progress tray side by side, recent runs tray below with the selected run marked. Kịch bản: header row carries the run picker; one tray holds queue and stage; a Gốc / Biến thể segmented switch heads the queue. Each role sees only its own tabs (R53). Hàng duyệt: one full-height tray with queue, evidence and decision columns. Thư viện: toolbar and table in one tray, tags as chips. Báo cáo: readout row, then distribution as labeled bars.

## Variant studio (R52)

- Parameter rows are calibration strips: a two-thumb Min–Max slider over the V1 allowed span with a dark `log` tick for the observed value, and a one-thumb slider for the generation value inside Min–Max. Number fields stay beside each slider for exact input.
- The four predicted conflict levels are the one memorable color system: Va chạm `#c8322b`, Rất nguy hiểm `#d4650f`, Nguy hiểm `#9a6b00` (dot `#e0ad1f`), An toàn `#17804f`, each on a soft tint and always with the text label. Suggestions show the level as a left rail plus pill, sorted from most to least dangerous.
- Suggestions are a preview with checkboxes (all ticked by default); nothing is created until **Sinh N kịch bản**. After creation the list turns into per-job progress rows with an **Mở** link to the new draft.
- Cơ bản / Nâng cao is a segmented control. Nâng cao hosts the Claude assistant; its proposal feeds the same tick list. Each suggest call merges into the list (deduped by values, earlier ticks kept), so the button reads **Gợi ý thêm** once a list exists; a note asks to untick when more than 50 are ticked.

## Log vs esmini comparison (R56, 2026-12-07)

- One dark evidence frame `#121a21` holds both map panels, the shared timeline and the jump chips, so the comparison reads as one instrument. Panel captions are two-level (`Log gốc` + `bản đồ AV2`, `esmini` + `.xosc + .xodr`) with a "cách nhau X m" chip on the right; a legend row above names Ego, the actor, background traffic and the dashed log ghost.
- Jump chips seek to the largest log–esmini deviation (amber, risk scale), the closest approach in the log and in esmini.
- Below the frame-dark controls sit light cards on `--surface`: the Ego–actor distance chart (log dashed muted, esmini solid teal, amber band for the gap, ink cursor, click to seek) and four metric tiles (closest log/esmini, largest deviation, RMSE, deviation now).
- Container queries: under 680 px the panels stack; a map panel under 360 px drops its subtitle and moves the distance chip to the bottom corner.

## Onboarding and feedback fixes (R63, R64, 2026-12-09)

- Toasts follow the theme: light mode is a white surface with ink text, a line border and a status-coloured left edge; dark mode keeps the dark slate. Never dark text on the dark slate.
- The signed-out `/` is a landing page, not a bare login: headline, the four-step flow as a numbered sequence (it really is a sequence), a short glossary, then the login card. **Xem ca mẫu** opens the static read-only case with a persistent "Ca mẫu, chỉ đọc" ribbon.
- The first-run tour is a small anchored card (step n/N, Tiếp / Bỏ qua) pointing at one nav item at a time; the topbar **?** button reopens it.
- The event window is a soft teal band on the replay timeline; time labels always say "trong log" or "trong kịch bản".

## Phone layout (R65)

- At ≤ 820 px the workspace has no tab strip. The top bar holds the brand mark, the current tab name and a **Menu** button on the right; the menu is a right-side drawer (nav items, system status, account, help, theme, logout) over a dimmed backdrop.
- At ≤ 640 px data tables become stacked cards: each cell shows its column label on the left and value on the right; row actions sit full width at the bottom of the card. Nothing important lives behind horizontal scroll.

## Desktop polish (2026-12-09)

- Displayed decimals use the Vietnamese comma everywhere (replay readouts, timeline, event times, report); SVG coordinates and number inputs keep the dot.
- Min/Max inputs show values rounded like the readouts (1 digit for m, m/s; 2 for s and accelerations) until the user types; the stored value is unchanged unless edited. "Giá trị tạo" keeps full precision.
- Report: pass rate is shown as a percentage of the 0–1 ratio; RMSE is the median with 2 digits.
- Review queue at 1051–1439 px narrows the side columns (≈212 / 262 px) so the simulator stage keeps ≈500 px; the simulator label sits above its select.
- The log ↔ esmini maps stay side by side until the comparison box is narrower than 540 px; the four metric tiles share one row from 600 px.
- An empty CARLA state says what to do next and offers **Xem 2D ngay**.
- Responsiveness: the 2 s poll only sets state when a payload changed (no idle re-render of the library), and the library renders 50 rows at a time with **Hiện thêm 50**, so switching tabs stays under ~0.2 s on a desktop CPU.

## Theme modes

- Light mode is always the default. Ignore the operating system's dark preference; the app turns dark only after the user switches it on.
- Offer a visible switch in the workspace header. Persist the user's explicit choice in local storage under scenariominer-theme.
- Dark mode uses a deep blue-gray canvas and sidebar, raised slate surfaces, high-contrast text, and the same semantic status colors. Use the teal action color `#157f83` and lighter teal `#7fd3d1` for links and selected states.
- Keep CARLA playback surfaces dark in both modes. Apply the selected palette to surrounding controls and panels; the 2D trajectory canvas may use its own data-visualization contrast.

## Screen patterns

- Keep a persistent product rail on desktop; switch to a labeled, horizontally scrollable navigation row on narrow screens.
- Use a wide review detail area beside the scenario queue. Keep simulator selection, camera selection and run action in one toolbar.
- Keep camera selection visible only for esmini and CARLA. CARLA changes the source while preserving playback time; 2D stays a separate trajectory comparison mode.
- On Hàng duyệt, let reviewers hide the queue and decision panel temporarily to focus on simulator evidence; keep the selected scenario and playback state intact.
- Sidebar collapse is a persisted navigation preference on desktop. On small screens, keep the labeled horizontal navigation row.
- Treat editable parameter ranges as drafts: preserve typed text through refresh, show field-level validation and unsaved state, and only mark them saved after the API accepts the update.
- Event and library filters operate on the loaded records and show the matching count. Do not imply server-side pagination or filtering.
- Keep simulator status, XML validation, and review decisions as separate facts. CARLA playback jobs must not overwrite or masquerade as esmini validation.
- When CARLA is unreachable, name the worker's configured CARLA server and the next diagnostic step; do not tell the reviewer to launch CARLA on the client.
- Label the Event-page sample videos as pre-recorded. Label reviewer CARLA media as a result from the current job.
- Put pending, running, succeeded and failed states beside the affected action. Pair state color with visible text and do not infer step completion from a percentage.

## Accessibility and responsive behavior

- Cursor spotlight is a subtle blue radial highlight confined to enabled buttons and scenario queue items. Follow mouse coordinates without React rerenders; retain selected states and focus rings. Disable for touch and reduced-motion preferences. Light mode uses a softer blue tint; dark mode uses a slightly brighter highlight. No global page glow.

- Use compact SVG play/pause and fullscreen icons with accessible names and tooltips. Theme playback sliders and scrollbars; align the account popup to the right edge of its trigger within the viewport. Both engineer and reviewer use the simulation viewer; review decisions remain reviewer-only. Preserve visible keyboard focus and explicit input labels. Custom selectboxes must support keyboard selection, close on selection, and avoid clipping at panel boundaries.
- Use status/alert live regions for simulator progress and errors.
- Respect reduced-motion preferences.
- At tablet width, stack the event queue and details. At mobile width, stack camera controls and make the primary action full width.
- Review at 1440, 1024 and 390 CSS px, including long tables and error text.

## Critique and audit record

The previous review flow selected a simulator but had no camera preset. A single CARLA clip did not show whether it was old or created by the current job. The updated controls name the simulator and camera, distinguish current CARLA jobs from legacy chase-only videos, and keep the current playback position and play/pause state when changing views. CARLA playback starts paused so reviewers can decide when to play.

The post-dark-mode workspace pass (before direction C) kept the Fira and blue identity and improves reading hierarchy for the real review workflow. Fullscreen CARLA uses video-first overlay controls; shortcut help is discoverable and does not reserve permanent side columns. Reviewers can focus on the evidence without losing the scenario, and operational UI states keep draft, pending, saved, failed, and retry states explicit.

UI/UX Pro Max searches favored a minimal Swiss-style dashboard with a compact density and Fira typography. I kept the existing product blue instead of the generated gold accent so navigation and actions remain consistent with the current ScenarioMiner identity. Small-text contrast, focus rings, and reduced-motion behavior were reviewed at source level. A manual source and browser review is recorded in `docs/UI_SIMULATOR_REVIEW.md` and `docs/PLAN_UI_AFTER_DARK_MODE.md`. The Impeccable runtime (`0.1.31`) was unavailable in the local cache, so no successful Impeccable critique/audit run is claimed. Native simulator verification remains separate because the CARLA endpoint was unavailable during this pass.

## ADAS workspace composition

The working surfaces should read as an evidence review bench, not a generic dashboard. Organize the screen by the reviewer’s decision path: **which event/run → what happened → what can I do next**. Use actual scene IDs, event windows, trajectory replay, simulation validity, and parameter ranges as the visual material. Avoid decorative road imagery and KPI tiles that do not help interpret a scenario.

- **Hàng duyệt:** queue, simulation viewer, and decision panel form three stable regions on wide screens. At tablet width, keep queue and viewer side by side and put the decision panel under the viewer. At phone width, stack queue → viewer → decision.
- **Sự kiện:** make the selected Run and dataset visible before the event list and replay. Keep the selected real event’s trajectory as the primary visual; put prerecorded CARLA examples in a collapsed disclosure at the end.
- Use the mono face (JetBrains Mono) only for IDs, timestamps, parameter values, and measurements. Use Be Vietnam Pro for action labels and explanation. Keep observed values distinct from editable suggested ranges.
- Use restrained blue for selection and primary actions; pair every status color with a readable text label. Use green/orange/blue only for semantic state or actor identity, never as decoration.
- Keep the evidence canvas visually quiet so actor paths, timestamps, and controls remain legible. Prefer one outer working surface with separators over nested cards.

The workspace arrangement is documented in `docs/PLAN_UI_ADAS_WORKSPACE.md` and the rendered implementation is in `apps/web/app/WorkspaceScreens.tsx` plus `apps/web/app/globals.css`.

## Evidence review polish

- Review headings lead with the event type, with scenario code and source window as supporting metadata. Reserve the widest region for evidence; use quiet separators, a narrower decision panel, and medium weight technical values.
- Place the focus-mode toggle beside the scenario status in the review header, without a separate toolbar row. Allow the header actions to wrap on narrow screens.
- A shared 2D/CARLA timeline places scrubbing above transport and speed controls. Offer 0.5×/1×/2× and replay without changing the simulation or creating a job. Preview tooltip shows simulation seconds at the pointer; keyboard focus shows the current time.

- Review viewer offers an optional large primary camera with smaller secondary views; keep video elements mounted when promoting a view. Keep the equal-three-view mode as default.
- Page headers show only the title and a focusable information icon. Descriptions belong in a tooltip available on hover, keyboard focus and tap; avoid duplicate eyebrow text.

- Focus mode uses a compact expand/collapse icon beside review status. The tooltip says “Mở rộng vùng mô phỏng” / “Khôi phục bố cục duyệt” to distinguish workspace layout from video fullscreen. Keep state visible with aria-pressed and selected styling.

- Decision panel keeps parameters, comment and decisions. Move ZIP download and draft label below simulation evidence. Put conditional comment requirements and role guidance in an accessible red information tooltip, retaining screen-reader descriptions. Keep Approve full width with Request changes/Reject side by side below it.

- Place ZIP download in the footer of the decision column, after decision actions. Keep CARLA job identity and layout buttons on a single wrapping header row without a separate view-count badge. Scale the desktop presentation group to 94% width while preserving camera proportions.

- Review identity places event title and scenario metadata inline beside status/focus controls, wrapping only when needed. Simulator label, selector and run action share a horizontal toolbar. Download follows immediately below decision buttons rather than being anchored to the panel bottom.

- Move pipeline XML/esmini status and source event duration to a collapsed “Thông tin kiểm chứng” section below review evidence, with explicit labels separating pipeline validation from CARLA playback. Keep proxy ego warnings visible in the decision panel. Simulator order: CARLA, 2D, esmini.


System status: use one compact sidebar disclosure with neutral icon, explicit API response state and configured pipeline mode. The panel uses theme tokens (`--surface`, `--line`, `--ink`), so it is light in light mode. A small dot in the summary turns green only when worker and CARLA are both confirmed (heartbeat, RPC or disabled), amber when one has no heartbeat or cannot connect, red when the API does not answer, and stays neutral while anything is unknown. No duplicate header badge.

Superseded on 2026-12-04 by direction C layout (below): screens no longer attach edge-to-edge to the shell.

Physics evidence stays below review media in collapsed disclosures, with explicit esmini reference versus CARLA job labels, actor-specific speed curves (solid/dashed), numerical RMS/max and independent inconclusive/error states. Never imply collision automatically invalidates a scenario; keep legacy video access.
