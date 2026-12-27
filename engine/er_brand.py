# Gracekeeper, a modified version of Save Garage by NotHGM. GNU GPL v3; see LICENSE and NOTICE.
"""Makes everything that goes out under this app's name say Gracekeeper: the PS5 screens, GarlicSaves and messages.

Also run as a script, to pair with the PS5 under this name: python er_brand.py <app folder> -
"""
import re
import sys
from pathlib import Path

NAME = 'Gracekeeper'
PAIRING = NAME + ' Pairing'
AGENT = NAME + '/1.0 (+https://github.com/jae-ux/erdtree-garage)'


def clean(text):
    """A message from the engine underneath, under this app's name. Its makers' own services keep their name."""
    if not isinstance(text, str):
        return text
    return re.sub(r"Save Garage(?!'s (?:own )?(?:backup|key))(?! by NotHGM)", NAME, text)


def apply(app):
    """Rename what the engine (imported as app) sends out. Safe to call more than once."""
    if getattr(app, '_gracekeeper', False):
        return
    garlic_client = getattr(app, 'G', None)
    if garlic_client is None:
        return
    import garlic
    app._gracekeeper = True
    garlic.DEVICE_NAME = NAME
    garlic_client.user_agent = AGENT
    kind = type(garlic_client)
    sign_in = kind.sign_in
    kind.client_header = lambda self: '%s: %s/1.0' % (garlic.CLIENT_HEADER, NAME)
    kind.sign_in = lambda self, *a, **k: sign_in(self, *a, **{'name': NAME, **k})

    spawn, py_cmd = app.spawn, app.py_cmd

    def named_spawn(args, env=None, stdin_text=None):
        if args[0] == 'poc.dt_source':
            env = dict(env or {}, DT_HOST_NAME=NAME)
        return spawn(args, env=env, stdin_text=stdin_text)

    def named_cmd(mod, *args):
        if mod == 'poc.dt_pair' and not app.FROZEN:
            return [app.PY, '-u', str(Path(__file__).resolve()), str(app.ROOT), *map(str, args)]
        return py_cmd(mod, *args)

    app.spawn, app.py_cmd = named_spawn, named_cmd


def pair(folder, args):
    sys.path[:0] = [str(Path(folder) / 'engine'), str(Path(folder) / 'vendor')]
    from poc import dt_pair
    dt_pair.HOST_NAME = PAIRING.encode('ascii')
    sys.argv = ['dt_pair', *args]
    dt_pair.main()


if __name__ == '__main__':
    pair(sys.argv[1], sys.argv[2:])
