Name:           plaster
Version:        0.1.0~beta1
Release:        1%{?dist}
Summary:        Dynamic wallpaper and ambient theme manager for GNOME

License:        GPL-3.0-only
URL:            https://github.com/sanoguel/plaster
Source0:        %{url}/archive/refs/tags/v0.1.0-beta1.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       python3-pywal
Requires:       python3-pystray

%description
Dynamic wallpaper and ambient theme manager for GNOME.

%prep
%autosetup -n plaster-0.1.0-beta1

%build
# Nothing to compile; purely interpreted python files and assets.

%install
# 1. Install project files and assets to system-wide share directory
install -d %{buildroot}%{_datadir}/plaster
cp -r plaster assets pyproject.toml requirements.txt %{buildroot}%{_datadir}/plaster/

# 2. Create the system-wide launch script dynamically
install -d %{buildroot}%{_bindir}
cat << 'EOF' > %{buildroot}%{_bindir}/plaster
#!/usr/bin/env bash
cd "%{_datadir}/plaster"
exec python3 -m plaster.main
EOF
chmod +x %{buildroot}%{_bindir}/plaster

# 3. Install the .desktop shortcut system-wide
install -d %{buildroot}%{_datadir}/applications
cat << 'EOF' > %{buildroot}%{_datadir}/applications/plaster.desktop
[Desktop Entry]
Type=Application
Name=Plaster
Comment=Dynamic Wallpaper Manager
Exec=%{_bindir}/plaster
Icon=plaster
Terminal=false
Categories=Utility;
EOF

# 4. Install the scalable icon
if [ -f "assets/plaster.svg" ]; then
    install -Dm644 assets/plaster.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/plaster.svg
elif [ -f "assets/plaster.png" ]; then
    install -Dm644 assets/plaster.png %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/plaster.png
fi

%files
%{_bindir}/plaster
%{_datadir}/plaster/
%{_datadir}/applications/plaster.desktop
%{_datadir}/icons/hicolor/scalable/apps/plaster.*

%changelog
* Tue Jul 28 2026 Sanoguel <sanoguel@users.noreply.github.com> - 0.1.0~beta1-1
- Initial beta release package
