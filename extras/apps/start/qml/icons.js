// Image sources for app icons: a one-colour glyph (image://icon/NAMES/COLOR, Breeze line art), the app's own
// theme icon in full colour (image://icon/NAME), or an icon file a desktop entry names by its path.
.pragma library

function fileUrl(path) {
    return "file://" + path.split("/").map(encodeURIComponent).join("/")
}

function url(icon, glyph, color) {
    if (glyph)
        return "image://icon/" + glyph + "/" + color
    if (!icon)
        return "image://icon/application-x-executable"
    if (icon.charAt(0) === "/")
        return fileUrl(icon)
    return "image://icon/" + icon + ",application-x-executable"
}
