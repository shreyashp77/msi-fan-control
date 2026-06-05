# Maintainer: shrey
pkgname=msi-fanctl
pkgver=0.1.0
pkgrel=1
pkgdesc="MSI laptop fan control CLI via the msi-ec kernel driver"
arch=('any')
url="https://github.com/BeardOverflow/msi-ec"
license=('MIT')
depends=('python' 'msi-ec-dkms')
makedepends=('python-build' 'python-installer' 'python-wheel')
source=("$pkgname-$pkgver.tar.gz")
sha256sums=('SKIP')

build() {
    cd "$srcdir/$pkgname-$pkgver"
    python -m build --wheel --no-isolation
}

package() {
    cd "$srcdir/$pkgname-$pkgver"
    python -m installer --destdir="$pkgdir" dist/*.whl

    install -Dm644 99-msi-ec.rules \
        "$pkgdir/usr/lib/udev/rules.d/99-msi-ec.rules"

    install -Dm644 /dev/null \
        "$pkgdir/etc/modules-load.d/msi-ec.conf"
    echo "msi-ec" > "$pkgdir/etc/modules-load.d/msi-ec.conf"
}
