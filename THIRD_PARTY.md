# Third-party notices

## ES-DE Linux system definitions

`src/romstart/systems.json` derives folder names, display labels, extensions
(case-folded), and ordered libretro core identifiers from the official
[ES-DE Linux system definitions](https://git.es-de.org/application/es-de-frontend/src/commit/273f3c207f9c487281232006fd54c95bcf41c592/resources/systems/linux/es_systems.xml).
The snapshot was retrieved on 2026-11-27 and verified against revision
`273f3c207f9c487281232006fd54c95bcf41c592`. Its source XML SHA256 is
`275bcd127fece2e467fd2e24976e05767c5d1308a1509f84d6733eff5abb7f89`.
RomStart includes entries with direct RetroArch core commands and omits those commands themselves.

The [ES-DE MIT license](https://git.es-de.org/application/es-de-frontend/src/branch/master/LICENSE) applies to the derived catalog.

```text
Copyright (c) 2024-2026 Northwestern Software AB
Copyright (c) 2020-2024 Leon Styhre
Copyright (c) 2014 Alec Lofquist

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Textual

[Textual](https://github.com/Textualize/textual) is an MIT-licensed runtime
dependency distributed separately.


## Arcade naming references

RomStart distributes empty FBNeo and MAME templates. Users can import local
machine lists in Settings or convert them with
`scripts/generate_arcade_references.py`. These operations extract machine
identifiers and descriptions, preserve available source attribution, and
write an independent UTF-8 TSV. Local imports are subject to their source’s
terms and do not grant redistribution rights.

- **FinalBurn Neo** publishes the
  [Arcade-only XML DAT](https://github.com/libretro/FBNeo/tree/master/dats).
  The [upstream license](https://github.com/finalburnneo/FBNeo/blob/master/src/license.txt)
  has non-commercial terms. The DAT credits FinalBurn Neo, and RomStart has
  no verified separate redistribution grant for the populated list.
- **MAME** publishes its machine-list XML in the
  [official release assets](https://github.com/mamedev/mame/releases).
  The list credits MAMEdev and contributors. Consult the chosen release’s
  COPYING notice and the [MAME license documentation](https://docs.mamedev.org/license.html)
  before redistributing a derived list. MAME is a registered trademark of
  Gregory Ember.

The source distribution includes the offline converter. All application
packages carry both empty templates and omit upstream machine lists. The
project license covers RomStart’s own code.
