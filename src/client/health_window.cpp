#include "ui_health_window.h"
#include "api_client.hpp"

#include <QApplication>
#include <QElapsedTimer>
#include <QJsonDocument>
#include <QJsonObject>
#include <QPainter>
#include <QTime>
#include <QTimer>

namespace {
constexpr auto sheet = R"(
    QWidget#HealthWindow { background: #f4f7f8; }
    QLabel { color: #142e42; font: 14px "Microsoft YaHei UI"; }
    QLabel#brand { font: 700 20px "Segoe UI"; color: #153a43; }
    QLabel#headline { font: 700 26px "Microsoft YaHei UI"; }
    QLabel#contextLabel, QLabel#lastCheck { color: #526a76; font-size: 13px; }
    QLabel#description, QLabel#clientInfo, QLabel#serverInfo, QLabel#dbInfo { color: #506673; }
    QFrame#panel { background: white; border: 1px solid #d7e0e4; border-radius: 12px; }
    QFrame#firstRule, QFrame#secondRule { background: #e2eaed; border: none; max-height: 1px; }
    QPushButton {
        background: #076960; color: white; border-radius: 7px;
        padding: 10px 22px; font: bold 14px "Microsoft YaHei UI";
    }
    QPushButton:hover { background: #05574f; }
    QPushButton:focus { border: 2px solid #123d42; padding: 8px 20px; }
    QPushButton:disabled { background: #618985; }
)";

QPixmap bookIcon() {
    QPixmap icon(80, 80);
    icon.setDevicePixelRatio(2.0);
    icon.fill(Qt::transparent);
    QPainter painter(&icon);
    painter.setRenderHint(QPainter::Antialiasing);
    painter.setPen(Qt::NoPen);
    painter.setBrush(QColor("#076960"));
    painter.drawRoundedRect(QRectF(1, 1, 38, 38), 10, 10);
    painter.setPen(QPen(Qt::white, 1.9, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    painter.setBrush(Qt::NoBrush);
    painter.drawPolyline(QPolygonF{{9, 12}, {20, 15}, {31, 12}, {31, 27},
                                    {20, 30}, {9, 27}, {9, 12}});
    painter.drawLine(20, 15, 20, 30);
    return icon;
}

void setReading(QLabel* label, const QString& text, const char* color) {
    label->setText(text);
    label->setStyleSheet(QStringLiteral("font-weight: 600; color: %1;").arg(color));
}

class HealthWindow final : public QWidget {
public:
    HealthWindow(int port, QString snapshot)
        : network_(port), url_(QString("http://127.0.0.1:%1/api/health").arg(port)),
          snapshot_(std::move(snapshot)) {
        ui_.setupUi(this);
        setMinimumSize(530, 406);
        setStyleSheet(sheet);
        const auto icon = bookIcon();
        ui_.logo->setPixmap(icon);
        setWindowIcon(QIcon(icon));
        ui_.clientInfo->setText(QString("Qt Widgets  %1").arg(qVersion()));
        ui_.serverInfo->setText(url_.authority());
        ui_.serverInfo->setToolTip(url_.toString());
        setReading(ui_.clientState, "已启动", green);
        connect(ui_.refresh, &QPushButton::clicked, this, &HealthWindow::check);
        QTimer::singleShot(0, this, &HealthWindow::check);
    }

private:
    void check() {
        ui_.refresh->setEnabled(false);
        ui_.headline->setText("正在检查连接");
        ui_.description->setText("正在通过本机服务验证数据库连接。");
        ui_.lastCheck->setText("正在请求 /api/health");
        setReading(ui_.serverState, "检查中", muted);
        setReading(ui_.dbState, "待检查", muted);

        elapsed_.start();
        network_.get("/api/health", {}, [this](desktop::HttpResult reply) {
            const int status = reply.status;
            const auto payload = QJsonDocument::fromJson(reply.body).object();
            const bool isJson = !reply.timedOut && reply.jsonResponse;
            const bool ready = isJson && status == 200
                && payload["status"] == "ok" && payload["database"] == "up";
            const bool degraded = isJson && status == 503 && payload["status"] == "degraded"
                && payload["database"] == "down"
                && payload["error"].toObject()["code"] == "DB_UNAVAILABLE";

            if (ready || degraded) {
                setReading(ui_.serverState, QString("HTTP %1").arg(status), ready ? green : amber);
                setReading(ui_.dbState, ready ? "已连接" : "不可用", ready ? green : amber);
                ui_.headline->setText(ready ? "连接正常" : "数据库暂不可用");
                ui_.description->setText(ready ? "本机服务已响应，数据库只读查询成功。"
                                               : "本机服务已响应，请检查服务端连接配置和 SQL Server 状态。");
            } else {
                setReading(ui_.serverState, status ? "响应异常" : "未连接", amber);
                setReading(ui_.dbState, "未验证", muted);
                ui_.headline->setText(status ? "服务响应不符合预期" : "无法连接本机服务");
                ui_.description->setText("请确认 LibraryServer 已启动，并核对客户端与服务端的端口。");
            }
            ui_.lastCheck->setText(QString("上次检查  %1   ·   %2 ms")
                .arg(QTime::currentTime().toString("HH:mm:ss")).arg(elapsed_.elapsed()));
            ui_.refresh->setEnabled(true);
            QTimer::singleShot(150, this, [this, ready, degraded] {
                if (!isVisible() || (!snapshot_.isEmpty() && !grab().save(snapshot_))) {
                    QApplication::exit(5);
                    return;
                }
                QApplication::exit(ready ? 0 : (degraded ? 3 : 4));
            });
        });
    }

    static constexpr auto green = "#02695e";
    static constexpr auto amber = "#a84c15";
    static constexpr auto muted = "#526a76";
    Ui::HealthWindow ui_;
    desktop::ApiClient network_;
    QElapsedTimer elapsed_;
    QUrl url_;
    QString snapshot_;
};
}  // namespace

int runHealthCheck(QApplication& app, int port, const QString& snapshot) {
    HealthWindow window(port, snapshot);
    window.show();
    return app.exec();
}
