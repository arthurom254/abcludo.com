Reactions
=========
1. Download the animated emoji you want from https://googlefonts.github.io/noto-emoji-animation/
   (choose "WebP"; the file is named after the code point, e.g. 1f60e.webp).
2. Drop the files in this folder.
3. List their codes in manifest.json, e.g. ["1f60e", "1f602", "1f44d"]. Multi-part emoji use dashes: "1f468-200d-1f4bb".

Anything not found here is loaded from fonts.gstatic.com, and if that is unreachable the plain emoji is shown.
