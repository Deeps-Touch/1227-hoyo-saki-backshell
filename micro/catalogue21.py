"""Render the same studio layout as v2.0, using the new shell."""
if __name__ == '__main__':
    import runpy
    import project20
    project20.BODY = project20.OUT / 'v3next'
    runpy.run_path(str(project20.HERE / 'catalogue.py'), run_name='__main__')
