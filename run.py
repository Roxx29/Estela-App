import sys

if len(sys.argv) > 2 and sys.argv[1] == "--login":  # proceso hijo del inicio de sesión de Google (sin Qt)
    from brillomusical.login import run
    sys.exit(run(sys.argv[2]))

from brillomusical.main import main

sys.exit(main())
