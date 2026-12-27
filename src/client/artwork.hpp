#pragma once
#include <QIcon>
#include <QSvgRenderer>
#include <QWidget>

namespace desktop {
enum class Icon {
    book, user, lock, eye, hidden, home, categories, books, people, card, history,
    search, borrowed, undo, logout, refresh, database, clock, arrow, check, warning
};
QIcon glyph(Icon, const QColor& color, int size = 20);
QPixmap brand(int size);

class Artwork final : public QWidget {
public:
    explicit Artwork(QWidget* parent = nullptr);
    void setDesk();
protected:
    void paintEvent(QPaintEvent*) override;
private:
    QSvgRenderer image_;
};
}  // namespace desktop
