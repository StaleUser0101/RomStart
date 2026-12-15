# Maintainer: StaleUser0101

pkgname=romstart
pkgver=0.2.1
pkgrel=1
install=romstart.install
pkgdesc='A Linux terminal frontend for RetroArch'
arch=('any')
url='https://github.com/StaleUser0101/RomStart'
license=('MIT')
depends=('python>=3.11' 'python-rich>=14.2.0' 'python-textual>=8.2.8'
         'python-textual<9' 'hicolor-icon-theme')
makedepends=('python-build' 'python-installer' 'python-setuptools>=1:77')
optdepends=('retroarch: launch games with compatible libretro cores')
source=("$pkgname-$pkgver.tar.gz")
sha256sums=('74ce77919597f01de697a257b477df590eb74baa5e6b0a46a9edabe5712724c9')

build() {
  cd "$pkgname-$pkgver"
  python -m build --wheel --no-isolation
}

check() {
  cd "$pkgname-$pkgver"
  XDG_CONFIG_HOME="$srcdir/check-config" XDG_DATA_HOME="$srcdir/check-data" \
    XDG_STATE_HOME="$srcdir/check-state" PYTHONPATH=src \
    python -m unittest discover -s tests -v
}

package() {
  cd "$pkgname-$pkgver"
  python -m installer --destdir="$pkgdir" dist/*.whl
  for set in arcade papercraft; do
    install -Dm644 assets/branding/romstart.svg.tpl "$pkgdir/usr/share/omarchy/icons/$set/romstart.svg.tpl"
  done
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
  install -Dm644 THIRD_PARTY.md "$pkgdir/usr/share/licenses/$pkgname/THIRD_PARTY.md"
}
