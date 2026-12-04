# Mobile Alerts Hub for Home Assistant

A Home Assistant integration for [Mobile Alerts](https://mobile-alerts.eu/) sensors. It reads measurements from the public Mobile Alerts cloud API, so no local gateway access is needed.

## Features

- One hub holds any number of sensors and fetches them all in a single API request. Each sensor is added with **Add sensor** on the hub's integration page and gets its own device.
- Every measurement a sensor reports becomes an entity, for example temperature, humidity, air pressure, rain, and wind speed, gust and direction. Measurement types not listed in the integration are still exposed, with their API field name as the entity name.
- Each sensor also gets a **Last seen** timestamp and a **Battery Status** low-battery sensor.
- With a phone ID configured, each sensor gets a **Warning** sensor and one binary sensor per alert flag set in the Mobile Alerts app.

## Requirements

- Home Assistant 2026.11 or newer.
- The 12-character sensor ID of each Mobile Alerts sensor, printed on the device.
- Optional: the phone ID from the Mobile Alerts app, to receive the alert flags you set up in the app.

## Installation

### HACS

1. In HACS, open the menu and choose **Custom repositories**.
2. Add `https://github.com/Grimberg111/ha-mobile-alerts-hub` with the type **Integration**.
3. Search for **Mobile Alerts Hub**, install it, and restart Home Assistant.

### Manual

1. Copy `custom_components/mobile_alerts_hub` into the `custom_components` folder of your Home Assistant configuration directory.
2. Restart Home Assistant.

## Setup

1. Go to **Settings → Devices & services → Add integration** and choose **Mobile Alerts Hub**.
2. Enter a hub name, an optional phone ID, and a polling interval.
3. On the hub's integration page, select **Add sensor**. Enter the sensor ID, and optionally a name and an area. The integration checks the ID with the Mobile Alerts service before adding the sensor.

Each sensor is listed under its hub. To remove a sensor, open the menu on the sensor's row and select **Delete**. This also removes its device and entities. A sensor ID can belong to only one hub.

### Options

To change these later, select **Configure** on the hub.

| Option | Default | Description |
| --- | --- | --- |
| Phone ID | empty | Enables the warning sensors. Clear it to remove them. |
| Polling interval | 60 s | Minimum 20 s. The API allows three requests per sensor per minute. |

## Troubleshooting

If the hub fails to set up, check that each of its sensors has reported recently in the Mobile Alerts app. To see the API calls, enable debug logging:

```yaml
logger:
  logs:
    custom_components.mobile_alerts_hub: debug
```

## Disclaimer

This project is not affiliated with or endorsed by Mobile Alerts. It uses the [public Mobile Alerts server API](https://mobile-alerts.eu/info/public_server_api_documentation.pdf).

## License

[MIT](LICENSE)
