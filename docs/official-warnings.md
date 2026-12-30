# Official warnings

Where a country's flood or weather service publishes its warnings openly, each station has two entities that show those that reach it:

| Entity | What it says |
| --- | --- |
| **Official Warning** (binary sensor) | `On` while a warning about water (floods, rain or thunder) is in force or announced for the station's place. `Off` when there is none. Unknown when nobody could tell for an hour |
| **Official Warning Grade** (sensor) | The most serious of them: `none`, `lowest`, `middle` or `highest` among the grades its issuer uses |

> **Don't rely on this for your safety.** The integration is unofficial. A warning can arrive late or not at all. For a real decision, go to the issuer's own page, which is linked in the `issuer_page` attribute.

This is not the same as **Flood Alert**. Flood Alert compares the river with levels you set, and no authority stands behind it. An official warning is in the words of the body that issued it, or a machine translation of them, and nothing you set changes it.

## Attributes

Official Warning has all the warnings in `warnings`, the most serious first. Each one has:

| Attribute | What it is |
| --- | --- |
| `headline`, `text` | The issuer's own words, neither shortened nor reworded, or a [translation](#translations) of them. A few issuers publish only a colour or a level, and then the words say what it means |
| `grade` | `lowest`, `middle` or `highest` |
| `language` | The language the issuer wrote in. It is that of your Home Assistant where the issuer writes in it, otherwise English or the issuer's own |
| `translated`, `translated_into` | Only on a translated warning: which of `headline` and `text` are a translation, and its language |
| `place` | The area it is for, where the issuer names one |
| `issued`, `confirmed`, `starts`, `ends` | The times, where they are given. A warning can be announced before it starts |
| `covers_station` | `true` when the issuer named the gauge or drew its area around it. `false` for a wider area, such as a county, or one just beside the gauge |
| `about_water` | `false` for a warning of wind, cold or fog, which some issuers publish in the same list. Those are listed and don't turn the binary sensor on |

Beside them stand `headline` (that of the most serious one), `issued_by`, `issuer_page` and `watches`:

- `rivers`: the issuer warns of rivers in flood.
- `larger_rivers`: only the larger rivers are watched, as in France. "Off" says nothing about a small one.
- `rain`: the issuer warns of rain and storms, **not of rivers in flood**. Where it is known, `rivers_warned_by` and `rivers_page` say who does.

## Translations

A warning about water that is not in the language of your Home Assistant is translated by the [Water Levels service](service.md). The translation takes the place of the issuer's words, and the cards mark it "(Translated)". The words as they were written are on the issuer's own page.

- It is a machine translation. For a real decision, read the issuer's own page.
- It is in English, French, German or Italian. For any other language it is in English.
- Warnings in English, French, German, Italian, Spanish, Portuguese and Chinese are translated. Of Japan's only the level is. Warnings in Czech, Latvian and others stay as they are.
- The place keeps its name, and a warning of wind or cold is not translated.
- A long or new warning can come in its issuer's words first and be translated 15 minutes later. The service makes only so many translations in a day, and after that a new warning stays in its issuer's words.

The language is the one under **Settings → System → General**, not that of each person's profile.

## Where there are warnings

| Issuer watches | Countries |
| --- | --- |
| Rivers | England, Wales, Germany, the United States, Norway, Czechia, Switzerland, Quebec, Iceland, Luxembourg, Latvia, Ireland (weather warnings, by county), Japan, Taiwan, and the Italian regions |
| Larger rivers only | France |
| Rain, not rivers | Canada, Spain, Austria, Finland, Slovenia, Brazil, and Hawke's Bay in New Zealand |

A station of another country has neither entity. Some publishers' terms don't allow it: SEPA's in Scotland are for non-commercial use only, and Lithuania's want a warning passed on faster than a home can ask for it. Poland, Flanders and Wallonia are read by Home Assistant itself, and have none. Each country's section under [Supported stations](countries.md) names who warns there. The service can gain an issuer with no update, and the two entities then appear by themselves within a day.

## How they are updated

Home Assistant asks the [Water Levels service](service.md) every 15 minutes about all your stations at once. A warning goes the moment it ends. If the service or the issuer can't be reached, the last answer stands for an hour, and then both entities are unknown: that is never shown as "no warning". Only the 10 stations the service keeps up to date are asked about, so any past that number are unknown too.

## Notify me

```yaml
automation:
  - alias: Official warning for my river
    triggers:
      - trigger: state
        entity_id: binary_sensor.myriver_official_warning
        from: "off"
        to: "on"
    actions:
      - action: notify.notify
        data:
          title: "{{ state_attr('binary_sensor.myriver_official_warning', 'issued_by') }}"
          message: "{{ state_attr('binary_sensor.myriver_official_warning', 'headline') }}"
          data:
            url: "{{ state_attr('binary_sensor.myriver_official_warning', 'issuer_page') }}"
```

To hear of a warning that is raised, use the same with a `state` trigger on `sensor.myriver_official_warning_grade` and `to: highest`.

## Credit

Every issuer's credit is in the `attribution` attribute of both entities, as its licence asks. See [Data & Attribution](attribution.md#official-warnings).
