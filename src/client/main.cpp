#include "client_controller.hpp"
#include <QApplication>
#include <QCommandLineParser>
#include <QFile>

int runHealthCheck(QApplication& app, int port, const QString& snapshot);
#ifdef LIBRARY_UI_DRIVER
void startUiDriver(QApplication& app);
#endif

int main(int argc, char* argv[]) {
    QApplication app(argc, argv);
    QApplication::setStyle("Fusion");
    app.setApplicationName("LibraryClient");
    QCommandLineParser parser;
    parser.addOption({"port", "Loopback HTTP port", "port", "18080"});
    parser.addOption({"smoke-test", "Check the visible health window and HTTP result, then exit"});
    parser.addOption({"snapshot", "Capture the health window during a smoke test", "png"});
#ifdef LIBRARY_UI_DRIVER
    parser.addOption({"ui-test", "Run the opt-in Qt Test driver"});
#endif
    if (!parser.parse(app.arguments()) || !parser.positionalArguments().empty()) { return 2; }
    bool valid = false;
    const int port = parser.value("port").toInt(&valid);
    if (!valid || port < 1 || port > 65535) { return 2; }
    if (parser.isSet("smoke-test")) { return runHealthCheck(app, port, parser.value("snapshot")); }
    QFile style(":/style.qss");
    if (!style.open(QIODevice::ReadOnly)) { return 3; }
    app.setStyleSheet(QString::fromUtf8(style.readAll()));
    desktop::ClientController controller(port);
    controller.start();
#ifdef LIBRARY_UI_DRIVER
    if (parser.isSet("ui-test")) { startUiDriver(app); }
#endif
    return app.exec();
}
