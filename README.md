# Oras Faucet — Home Assistant integration

A small custom integration that reads the Bluetooth Low Energy advertisements
from an **Oras / Hansa / Amphiro electronic faucet** and exposes the two values
those advertisements carry:

- **Battery** — percentage
- **Serial number** — the serial number broadcast by the faucet

The faucet is only listened to. No connection is opened, no vendor account or
cloud service is used, and nothing is written back to the device.

## Why an integration and not an add-on?

Home Assistant **add-ons** run in their own Docker container. They cannot see
Home Assistant's Bluetooth stack and they cannot receive advertisements from
ESPHome Bluetooth proxies. The advertisements arrive inside Home Assistant's
`bluetooth` integration, so the correct form factor is a **custom integration**,
which is what this repository provides.

## Requirements

- Home Assistant **2024.10** or newer.
- A Bluetooth adapter, or an ESPHome Bluetooth proxy, within range of the
  faucet. The faucet usually sits under a basin, sometimes behind metal — a
  proxy with an external antenna is worth the trouble.
- The faucet must broadcast the Oras advertisement under one of the known
  company identifiers: **0x0131** (older Amphiro/Hansa module) or **0x0A08**
  (Oras Oy), with the payload described below.

## Installation

### HACS (recommended)

1. In HACS, open **Integrations → ⋮ → Custom repositories**.
2. Add this repository's URL with category **Integration**.
3. Install **Oras Faucet**, then restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Oras Faucet**.

### Manual

Copy the `custom_components/oras_faucet` folder into your Home Assistant
`config/custom_components/` directory (the result must be
`config/custom_components/oras_faucet/manifest.json`) and restart Home
Assistant.

## Configuration

The faucet is discovered automatically, but only while it is advertising. It
typically advertises for a short moment roughly every five minutes, so give it
a little time after restarting Home Assistant.

- **Automatic:** a discovered faucet appears under **Settings → Devices &
  services** as a newly discovered device. Confirm it.
- **Manual:** choose **Add integration → Oras Faucet** and pick the faucet from
  the list of devices that have advertised recently.

Each faucet becomes one device with two entities:

| Entity | Device class | Notes |
| --- | --- | --- |
| Battery | `battery` | Percentage reported in the advertisement |
| Serial number | — | Diagnostic entity; the serial broadcast by the faucet |

The serial number is also stored on the device itself: it is shown as the
device's **Serial number** under Device info and registered as a device
identifier, so Home Assistant recognises the same faucet even if its Bluetooth
address changes (for example after a battery replacement). When such a faucet
advertises from a new address, the next discovery moves the existing config
entry to the new address automatically.

## Advertisement format

The faucet broadcasts 18 bytes of manufacturer data under a Bluetooth SIG
company identifier. Two are known to occur:

| Company ID | Assigned to | Notes |
| --- | --- | --- |
| `0x0131` (305) | older Amphiro/Hansa module | Used by the Theengs `ORAS` decoder |
| `0x0A08` (2568) | Oras Oy | Newer Oras faucets |

Home Assistant exposes the payload **without** the two company-identifier
bytes:

| Offset | Size | Meaning |
| --- | --- | --- |
| 0 | 1 | Reserved / version; `0x00` on older modules, `0x0B` observed on `0x0A08` |
| 1 | 1 | Battery percentage; bit 7 is a flag, mask with `0x7F` |
| 2 | 1 | `0x00` (reserved) |
| 3 | 10 | ASCII serial number / device name, NUL and space padded |
| 13 | 5 | `0x00 0x20 0x20 0x20 0x20` (fixed trailer) |

Real raw advertisement from nRF Connect (Oras Oy module, serial `2539122367`,
100 % battery):

```
02 01 06                             Flags
05 09 4F 52 41 53                    Local name: "ORAS"
15 FF 08 0A 0B 64 00 ...             Manufacturer data, company 0x0A08
      ^^^^^ company ID
            ^^ battery 0x64 = 100 %
   32 35 33 39 31 32 32 33 36 37      ASCII serial "2539122367"
   00 20 20 20 20                    trailer
```

The payload format is the same for the older `0x0131` modules (for example
`31 01 00 64 00 "2111007935" 00 20 20 20 20`) and is documented by the Theengs
decoder as model `ORAS`.

## How it works

The integration registers a passive Bluetooth processor for the faucet's
address. Every advertisement that Home Assistant (or a proxy) hears is passed to
`parser.parse_advertisement()`, which validates the payload and extracts the
serial number and battery level. Values are pushed to the entities as they
arrive; there is no polling and no BLE connection.

## Troubleshooting

**The faucet is never discovered**

- Confirm the faucet actually advertises under manufacturer ID `0x0131` or
  `0x0A08`. On Android, *nRF Connect* shows the raw advertisement; in Home
  Assistant,
  **Settings → Devices & services → Bluetooth → Configure** (or the
  `bluetooth` integration's advertisement monitor) shows what each adapter
  hears.
- Check range. Faucets under a basin are often heard at −86 dBm by a nearby
  board but not at all through a wall. Move an ESPHome proxy close to it.
- Wait at least one advertisement interval (about five minutes).
- The integration uses **active** scanning so that advertisement data carried in
  scan responses is captured as well.

You can paste a raw advertisement into the bundled decoder to see exactly what
the integration will read from it:

```console
python tools/decode_adv.py "02010605094F52415315FF080A0B6400323533393132323336370020202020"
```

**Entities became unavailable**

The faucet sleeps between advertisements. Home Assistant marks a device
unavailable when it has not heard from it for a while, so a brief
`unavailable` state between wake-ups is expected. Values are restored after a
restart.

**The device address changed**

Some Oras faucets generate a new Bluetooth address when the battery is
replaced. The serial number is stored on the device, and a discovery from the
new address with the same serial updates the existing config entry
automatically (the message will say the address was updated). If you still end
up with two entries, remove the stale one.

**Several faucets**

Add each one separately. They are independent config entries and devices.

## Scope and limitations

- The advertisement only contains the serial number and battery level. Water
  usage, valve state and settings are **not** part of the advertisement; reading
  those needs a BLE connection, which this integration deliberately does not
  make.
- Only the advertisement is decoded. Nothing is authenticated or written, so
  the integration cannot open the valve, run a cleaning cycle or change
  settings.
- The serial field is the value the faucet broadcasts; on some devices it is
  the device name as shipped rather than a printed serial.

## Branding

Home Assistant 2026.3 and newer read the integration icon and logo from a
`brand/` folder inside the integration, so no separate repository is needed:

```
custom_components/oras_faucet/brand/
├── icon.png            256x256
├── icon@2x.png         512x512
├── logo.png            640x256
├── logo@2x.png         1280x512
├── dark_icon.png       256x256
├── dark_icon@2x.png    512x512
├── dark_logo.png       640x256
└── dark_logo@2x.png    1280x512
```

The files in this repository are **placeholders** generated by
`tools/make_brand_assets.py`. Replace them with the official Oras artwork
(same names and sizes) before publishing. The Home Assistant requirements are:

- PNG, compressed for the web, transparent background preferred.
- The icon is square: 256x256, or 512x512 for `@2x`.
- The logo keeps the brand aspect ratio, preferably landscape; its shortest
  side is 256 px, or 512 px for `@2x`.
- `dark_*` versions are only needed when the default images do not work on a
  dark background.

Regenerate the placeholders with:

```console
python tools/make_brand_assets.py
python tools/make_brand_assets.py --brand-colour "#003B5C" --text ORAS
```

Home Assistant caches brand images, so restart Home Assistant (and hard-refresh
the browser) after changing them. On Home Assistant older than 2026.3, custom
integrations used the [`home-assistant/brands`](https://github.com/home-assistant/brands)
repository instead; local `brand/` folders are ignored there.

## Development

The parser has no Home Assistant dependencies and is covered by unit tests:

```console
python -m pip install -r requirements_test.txt
python -m pytest
```

The test vectors come from the Theengs decoder's `ORAS` test cases and from a
real advertisement captured with nRF Connect.

## References

- Theengs Decoder, model `ORAS` — <https://decoder.theengs.io/devices/ORAS.html>
- `bipsendk/OrasFaucet` — Home Assistant custom component for the same
  advertisements
- `skjall/home-assistant-hansa-ble` and its `docs/protocol.md` — Oras/Hansa BLE
  protocol notes

This is independent interoperability work. It is not affiliated with,
endorsed by, or supported by Oras, Hansa or Amphiro. All trademarks belong to
their owners.

## License

MIT — see [LICENSE](LICENSE).
