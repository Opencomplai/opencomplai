@echo off
rem Runs the pinned opencomplai release through uv; nothing else is installed.
uv tool run --from opencomplai==@VERSION@ opencomplai %*
