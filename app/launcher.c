/* Tiny Mach-O wrapper: macOS only opens an app whose executable is a real program,
   so this runs the launch script that install_app.sh copies into the bundle. */
#include <stdlib.h>

int main(void) {
    /* install_app.sh replaces __SCRIPT__ with the absolute path of the launch script. */
    system("/bin/bash '__SCRIPT__' > /dev/null 2>&1");
    return 0;
}
