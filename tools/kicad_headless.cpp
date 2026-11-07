// KiCad 10.0.1/macOS headless workaround. DRC with findings posts a view-only
// action, which queries the mouse and aborts in a sandbox without WindowServer.
// Replace only cursor coordinates with (0,0); DRC geometry/rules are untouched.
// Upstream 10.0 already guards this call with `if (view)` in board_commit.cpp.
// Build: clang++ -dynamiclib -Wl,-undefined,dynamic_lookup this.cpp -o output.dylib
struct wxPoint { int x; int y; };
extern void wxGetMousePosition(int*, int*);
extern wxPoint wxGetMousePosition();
static void headless_coords(int* x, int* y) { if(x)*x=0; if(y)*y=0; }
static wxPoint headless_point() { return {0,0}; }
struct Interpose { const void* replacement; const void* original; };
__attribute__((used,section("__DATA,__interpose")))
static const Interpose cursor_only[] = {
    {(const void*)headless_coords, (const void*)static_cast<void(*)(int*,int*)>(wxGetMousePosition)},
    {(const void*)headless_point, (const void*)static_cast<wxPoint(*)()>(wxGetMousePosition)}
};
