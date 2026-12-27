# Oslofjordtunellen

Home Assistant viser meldt fremkommelighet på E134 gjennom Oslofjordtunnelen. Tjenesten følger også innfartsveiene ved Verpen og Måna. En stenging på innfartsveien kan derfor gi stengt status selv om selve tunnelen er åpen.

## Installasjon for testing

1. Legg til `https://github.com/isimagan/HA-Oslofjordtunellen` som tilpasset pakkelager for integrasjoner i Marketplace eller HACS. Velg standardgrenen `master` hvis du får spørsmål om versjon.
2. Last ned **Oslofjordtunellen** og start Home Assistant på nytt.
3. Gå til **Innstillinger → Enheter og tjenester → Legg til integrasjon**, søk etter **Oslofjordtunellen** og bekreft. Du trenger ingen API-nøkkel.

Du kan også kopiere `custom_components/oslofjordtunellen` til `config/custom_components/oslofjordtunellen`, starte på nytt og følge trinn 3.

## Entiteter

| Entitet | Hva den viser |
| --- | --- |
| `sensor.oslofjordtunellen_status` | Samlet status med ikonet `mdi:circle` og attributtet `color`. |
| `binary_sensor.oslofjordtunellen_roadworks` | Veiarbeid eller vedlikehold som pågår nå, også ved fri passasje. |
| `binary_sensor.oslofjordtunellen_traffic_incident` | Aktiv trafikkhendelse, for eksempel en ulykke, et havari eller et hinder i veien. |

Veiarbeid og trafikkhendelser kan være aktive samtidig. Bare gjeldende meldinger teller. En midlertidig fartsgrense eller et endret kjøremønster alene endrer ikke statusen.

| Tilstand | Norsk visning | Farge |
| --- | --- | --- |
| `open` | Åpen | `#4CAF50` |
| `restricted` | Redusert fremkommelighet | `#FFC107` |
| `closed_towards_drammen` | Stengt mot Drammen | `#FF9800` |
| `closed_towards_drobak` | Stengt mot Drøbak | `#FF9800` |
| `closed` | Stengt | `#F44336` |
| `unavailable` | Utilgjengelig | Bruk `#9E9E9E` som reserve i kortet. |

Kortet må støtte å lese fargen fra attributtet. Home Assistant kan utelate attributter når entiteten er utilgjengelig.

Full stenging har høyest prioritet. To separate stenginger i motsatt retning gir også stengt status. Ved stenging i én retning brukes stedsbeskrivelsen for å identifisere retningen. Uavklart retning gir utilgjengelig status. Stengte enkeltfelt eller manuell dirigering gir redusert fremkommelighet.

## Datakilde og begrensninger

Inneholder data fra [Statens vegvesen](https://dataut.vegvesen.no/nb/dataservice/trafikkmeldinger-api) under [Norsk lisens for offentlige data](https://data.norge.no/nlod/no/2.0). Integrasjonen henter DATEX II 3.1 via WFS-laget `Situation` hvert minutt. Den filtrerer på E134 i et geografisk utsnitt rundt tunnelen. Utsnittet er en tilnærming til strekningen Gullhaug–Månakrysset.

Åpen betyr at det ikke finnes kjente vesentlige hindringer i meldingene. Meldinger kan være forsinket, og enkelte typer regulering kan mangle. Integrasjonen leser ingen fysiske bommer. Sjekk [Vegvesen trafikk](https://www.vegvesen.no/trafikk/) ved tvil.

Ved nettverksfeil, ufullstendig svar eller data eldre enn ti minutter blir entitetene utilgjengelige. Tidspunktene for gjentakende meldinger tolkes i norsk tid.

## Utvikling

Kjør `python -m unittest discover -s tests` fra roten av prosjektet. Testene bruker lokale eksempler og trenger ingen nettverkstilgang.
