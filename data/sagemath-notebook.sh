#!/bin/sh
# Start JupyterLab with the SageMath kernel, rooted at the user's home.
# The browser is opened on the host through the OpenURI portal (xdg-open).
cd "$HOME" || exit 1
exec /app/bin/sage -n jupyterlab "$@"
