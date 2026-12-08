# Premium Burgundy — UI implementation

The redesign is isolated to app/ui. Database schema, services, validation, machine learning, analytics calculations and import/export modules are unchanged. All 53 functional tests and the five original GUI tests are unchanged.

Shared components: 36 px buttons, 6 px button corners, native Segoe UI typography, 184/154/118 × 28 px readiness/severity/status indicators, 52 px table rows, semantic colors and dark scrollbars. Navigation icons have SVG sources and high-resolution PNG assets consumed by CTkImage. Hover transitions use cancellable after callbacks.

Dashboard counters and readiness come from existing services. Bug search and filters call the same service; reset is presentation-only. Record dialogs retain original validation and save callbacks. Analytics rendering moved into a UI-only chart adapter over the existing report. CSV/JSON operations and path protection use original functions.

Validation: pip check passed; compileall passed; 53 functional tests passed; five isolated GUI invocations passed. Screenshot workflow uses a temporary imported demo database, captures six screens and two forms, and checks filter bounds at 1000×650, 1280×720, 1366×768 and 1920×1080. Run `python -m docs.capture_ui`. The working database is not used.

Visual audit corrected indicator labels covering outlines, oversized table cells, light controls, callback binding, graph legend contrast and category clipping (full category now lives in the context panel). Native file choosers retain platform styling. System Windows DPI switching was not performed; CustomTkinter retains its automatic scaling. Large tables currently create native row widgets; no virtualization performance claim is made. Exact pixel equivalence with HTML is not claimed: desktop tables use scrolling, and small windows use the scrollable content area.

Approved design source: ui_mockups/palettes/burgundy.html and ui_mockups/v7/. Actual screenshots: screenshots/.
