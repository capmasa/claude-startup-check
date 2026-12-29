"""Entry point of the installed command. The scripts themselves are the single files at the repository root;
the build copies them into this package, so `python3 startup.py` and `claude-startup-check` run the same code."""
import importlib,sys
NAME='claude-startup-check'
SUB={'wakecheck':'test a pre-run check for scheduled agent runs (experimental; macOS and Linux)','repeat':'count repeated steps and hidden check failures in local history'}
def load(name,old,new):
    m=importlib.import_module('.'+name,__package__)
    m.__doc__=(m.__doc__ or '').replace(old,new)  # help text shows the command the user really typed
    return m
def main(a=None):
    a=sys.argv[1:] if a is None else a
    if a==['--version']:
        from importlib.metadata import version
        print(NAME,version(NAME));return 0
    if a and a[0]=='wakecheck':
        try: m=load('wakecheck','  wakecheck.py',f'  {NAME} wakecheck')
        except ImportError: sys.exit('wakecheck needs macOS or Linux')
        return m.main(a[1:])
    if a and a[0]=='repeat': return load('repeat','python3 repeat.py',f'{NAME} repeat').cli(a[1:])
    if a and not a[0].startswith('-'): sys.exit(f'unknown command: {a[0]}. Try {NAME} --help')
    m=load('startup','python3 startup.py',NAME);r=m.main(a)
    if '-h' in a or '--help' in a: print('Other commands:\n'+'\n'.join(f'  {NAME} {k:<10} {v}' for k,v in SUB.items())+f'\n  {NAME} --version')
    return r
