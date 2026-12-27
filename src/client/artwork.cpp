#include "artwork.hpp"
#include <QPainter>

namespace desktop {
namespace {
const char* path(Icon type) {
    switch (type) {
    case Icon::book: return "M12 7Q8 4 2 5V19Q8 18 12 21Q16 18 22 19V5Q16 4 12 7V21";
    case Icon::user: return "M16 7a4 4 0 1 1-8 0a4 4 0 0 1 8 0M4 21q0-7 8-7t8 7";
    case Icon::lock: return "M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2M7 10V7a5 5 0 0 1 10 0v3M12 14v3";
    case Icon::eye: return "M2 12q10-15 20 0-10 15-20 0M15 12a3 3 0 1 1-6 0a3 3 0 0 1 6 0";
    case Icon::hidden: return "M3 3l18 18M9 5q7-3 13 7l-3 4M5 8l-3 4q5 9 14 6M10 10q-3 5 4 5";
    case Icon::home: return "M3 10L12 3L21 10V20H15V14H9V20H3Z";
    case Icon::categories: return "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z";
    case Icon::books: return "M3 4h4v16H3zM9 4h4v16H9zM14 5l4-1 4 15-4 1zM4 8h2m4 8h2";
    case Icon::people: return "M13 7a4 4 0 1 1-8 0a4 4 0 0 1 8 0M2 20q0-6 7-6t7 6M16 4q6 3 0 7m2 4q4 1 4 5";
    case Icon::card: return "M2 5h20v14H2zM10 10a2 2 0 1 1-4 0a2 2 0 0 1 4 0M5 16q3-5 6 0M14 10h5m-5 4h4";
    case Icon::history: return "M3 9a9 9 0 1 1 0 6M3 4v5h5M12 7v6l4 2";
    case Icon::search: return "M17 10a7 7 0 1 1-14 0a7 7 0 0 1 14 0M15 15l6 6";
    case Icon::borrowed: return "M5 3h14v18l-7-4-7 4zM9 9h6";
    case Icon::undo: return "M9 4L3 10l6 6M3 10h11q7 0 7 6t-7 5";
    case Icon::logout: return "M11 3H4v18h7M10 12h11m-5-5 5 5-5 5";
    case Icon::refresh: return "M3 10a9 9 0 0 1 16-4l2 3m0-5v5h-5M21 14a9 9 0 0 1-16 4l-2-3m0 5v-5h5";
    case Icon::database: return "M20 6a8 3 0 1 1-16 0a8 3 0 1 1 16 0v12a8 3 0 1 1-16 0V6M4 12a8 3 0 1 0 16 0";
    case Icon::clock: return "M21 12a9 9 0 1 1-18 0a9 9 0 0 1 18 0M12 7v6l4 2";
    case Icon::arrow: return "M3 12h17M14 6l6 6-6 6";
    case Icon::check: return "M4 12l5 5L20 6";
    case Icon::warning: return "M21 12a9 9 0 1 1-18 0a9 9 0 0 1 18 0M12 7v6m0 3v.5";
    }
    return "";
}
}  // namespace

QIcon glyph(Icon type, const QColor& color, int size) {
    const auto svg = QStringLiteral(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'>"
        "<path d='%1' stroke='%2' stroke-width='1.75' stroke-linecap='round'"
        " stroke-linejoin='round' fill='none'/></svg>").arg(path(type), color.name());
    QSvgRenderer renderer(svg.toUtf8());
    QPixmap picture(size * 2, size * 2);
    picture.setDevicePixelRatio(2);
    picture.fill(Qt::transparent);
    QPainter painter(&picture);
    renderer.render(&painter, QRectF(0, 0, size, size));
    painter.end();
    return QIcon(picture);
}
QPixmap brand(int size) {
    QPixmap result(size * 2, size * 2);
    result.setDevicePixelRatio(2);
    result.fill(Qt::transparent);
    QPainter painter(&result);
    painter.setRenderHint(QPainter::Antialiasing);
    painter.scale(size / 48.0, size / 48.0);
    painter.setPen(Qt::NoPen);
    painter.setBrush(QColor("#f6ce81"));
    painter.drawRoundedRect(QRectF(0, 0, 48, 48), 13, 13);
    painter.setBrush(QColor("#114437"));
    painter.drawPolygon(QPolygonF{{8,14},{22,19},{22,37},{8,32}});
    painter.drawPolygon(QPolygonF{{26,19},{40,14},{40,32},{26,37}});
    painter.drawPolygon(QPolygonF{{13,8},{23,12},{23,16},{13,12}});
    painter.drawPolygon(QPolygonF{{25,12},{35,8},{35,12},{25,16}});
    return result;
}

Artwork::Artwork(QWidget* parent) : QWidget(parent), image_(QStringLiteral(":/art/library.svg")) {
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
    setAttribute(Qt::WA_TransparentForMouseEvents);
}
void Artwork::setDesk() { image_.load(QStringLiteral(":/art/desk.svg")); }
void Artwork::paintEvent(QPaintEvent*) {
    QPainter painter(this);
    auto region = image_.defaultSize().scaled(size(), Qt::KeepAspectRatio);
    image_.render(&painter, QRectF((width() - region.width()) / 2.0,
                                  (height() - region.height()) / 2.0,
                                  region.width(), region.height()));
}
}  // namespace desktop
