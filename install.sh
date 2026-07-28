#!/usr/bin/env bash
set -e

# Define user-local installation directories and manifest
INSTALL_DIR="$HOME/.local/share/plaster"
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
MANIFEST_FILE="$INSTALL_DIR/install_manifest.txt"

# --- UNINSTALL ROUTINE ---
if [ "$1" == "--uninstall" ]; then
    echo "Uninstalling Plaster from user space..."
    
    # 1. Remove files tracked via manifest if it exists
    if [ -f "$MANIFEST_FILE" ]; then
        while IFS= read -r target; do
            if [ -e "$target" ]; then
                rm -rf "$target"
                echo "Removed: $target"
            fi
        done < "$MANIFEST_FILE"
    fi

    # 2. Clean up static target paths explicitly just in case
    rm -f "$APP_DIR/plaster.desktop"
    rm -f "$ICON_DIR/plaster.png"
    rm -f "$ICON_DIR/plaster.svg"
    rm -rf "$INSTALL_DIR"

    # 3. Refresh desktop database
    if command -v update-desktop-database &> /dev/null; then
        update-desktop-database "$APP_DIR" || true
    fi

    echo "Uninstallation complete!"
    exit 0
fi
# -------------------------

echo "Installing Plaster to user space..."

# 1. Create target directories if they don't exist
mkdir -p "$INSTALL_DIR"
mkdir -p "$APP_DIR"
mkdir -p "$ICON_DIR"

# 2. Copy project files to the local share directory
cp -r . "$INSTALL_DIR/"

# Initialize the installation manifest to track created artifacts for future uninstallation
cat << EOF > "$MANIFEST_FILE"
$APP_DIR/plaster.desktop
$ICON_DIR/plaster.png
$ICON_DIR/plaster.svg
EOF

# 3. Set up the virtual environment inside the install path
echo "Setting up virtual environment..."
python3 -m venv "$INSTALL_DIR/venv"
"$INSTALL_DIR/venv/bin/pip" install --upgrade pip

if [ -f "$INSTALL_DIR/requirements.txt" ]; then
    "$INSTALL_DIR/venv/bin/pip" install -r "$INSTALL_DIR/requirements.txt"
fi

# 4. Create the launch script dynamically inside the installation directory
cat << EOF > "$INSTALL_DIR/plaster-launch.sh"
#!/usr/bin/env bash
cd "$INSTALL_DIR"
exec python3 -m plaster.main
EOF
chmod +x "$INSTALL_DIR/plaster-launch.sh"

# 5. Install the .desktop shortcut
cat << EOF > "$APP_DIR/plaster.desktop"
[Desktop Entry]
Type=Application
Name=Plaster
Comment=Dynamic Wallpaper Manager
Exec=$INSTALL_DIR/plaster-launch.sh
Icon=plaster
Terminal=false
Categories=Utility;
EOF

# 6. Install the icon (checking for png or svg)
if [ -f "$INSTALL_DIR/assets/plaster.png" ]; then
    cp "$INSTALL_DIR/assets/plaster.png" "$ICON_DIR/plaster.png"
elif [ -f "$INSTALL_DIR/assets/plaster.svg" ]; then
    cp "$INSTALL_DIR/assets/plaster.svg" "$ICON_DIR/svg"
fi

# 7. Refresh desktop database
if command -v update-desktop-database &> /dev/null; then
    update-desktop-database "$APP_DIR" || true
fi

echo "Installation complete! Plaster is now available in your application menu."
