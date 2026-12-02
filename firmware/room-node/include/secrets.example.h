// secrets.example.h — MẪU, được commit lên GitHub (giá trị giả).
// Cách dùng: copy file này thành "secrets.h" (cùng thư mục) rồi điền giá trị thật.
// "secrets.h" đã nằm trong .gitignore nên không bao giờ bị đẩy lên GitHub.
#pragma once

#define WIFI_SSID        "your-wifi-or-hotspot"
#define WIFI_PASSWORD    "your-wifi-password"

#define COREIOT_HOST     "app.coreiot.io"   // đã kiểm chứng (gateway + simulator chạy với host này)
#define COREIOT_PORT     1883

// Access token của device "ss-room-node" (CoreIOT → Devices → ss-room-node → Copy access token)
#define ROOM_NODE_TOKEN  "PASTE_ROOM_NODE_ACCESS_TOKEN"
