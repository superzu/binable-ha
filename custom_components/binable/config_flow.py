"""Configurazione da interfaccia: indirizzo, chiave API facoltativa, intervallo."""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    CountrySelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    Address,
    BinableAddressError,
    BinableAuthError,
    BinableClient,
    BinableData,
    BinableError,
    BinableRateLimitError,
)
from .const import (
    API_KEY_URL,
    CONF_CITY,
    CONF_COUNTRY,
    CONF_HOUSE_NUMBER,
    CONF_SCAN_INTERVAL_HOURS,
    CONF_STREET,
    CONF_ZIP,
    DEFAULT_COUNTRY,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
    MAX_SCAN_INTERVAL_HOURS,
    MIN_SCAN_INTERVAL_HOURS,
    SITE_URL,
)

_LOGGER = logging.getLogger(__name__)

PLACEHOLDERS = {"site_url": SITE_URL, "key_url": API_KEY_URL}
PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _address(data: Mapping[str, Any]) -> Address:
    return Address(
        street=str(data[CONF_STREET]),
        house_number=str(data[CONF_HOUSE_NUMBER]),
        zip=str(data[CONF_ZIP]),
        city=str(data[CONF_CITY]),
        country=str(data[CONF_COUNTRY]),
    )


async def _validate(
    flow: ConfigFlow | OptionsFlow, address: Address, api_key: str | None
) -> tuple[BinableData | None, dict[str, str]]:
    """Esegue una richiesta di prova; restituisce i dati oppure gli errori del form."""
    client = BinableClient(async_get_clientsession(flow.hass), address, api_key)
    try:
        return await client.async_fetch(), {}
    except BinableAuthError:
        return None, {CONF_API_KEY: "invalid_auth"}
    except BinableAddressError:
        return None, {"base": "address_not_covered"}
    except BinableRateLimitError:
        return None, {"base": "rate_limited"}
    except BinableError:
        return None, {"base": "cannot_connect"}
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Errore inatteso durante la verifica")
        return None, {"base": "unknown"}


class BinableConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
            address = _address(user_input)
            params = address.as_params()
            await self.async_set_unique_id(
                "|".join(params[k].casefold() for k in ("country", "zip", "city", "street", "houseNumber"))
            )
            self._abort_if_unique_id_configured()

            api_key = user_input.get(CONF_API_KEY) or None
            data, errors = await _validate(self, address, api_key)
            if data is not None:
                title = f"{address.street} {address.house_number}, {address.city}"
                entry_data = {
                    CONF_STREET: address.street,
                    CONF_HOUSE_NUMBER: address.house_number,
                    CONF_ZIP: address.zip,
                    CONF_CITY: address.city,
                    CONF_COUNTRY: params["country"],
                }
                if api_key:
                    entry_data[CONF_API_KEY] = api_key
                return self.async_create_entry(title=title, data=entry_data)

        default_country = (self.hass.config.country or DEFAULT_COUNTRY).upper()
        schema = vol.Schema(
            {
                vol.Required(CONF_STREET): str,
                vol.Required(CONF_HOUSE_NUMBER): str,
                vol.Required(CONF_ZIP): str,
                vol.Required(CONF_CITY): str,
                vol.Required(CONF_COUNTRY, default=default_country): CountrySelector(),
                vol.Optional(CONF_API_KEY): PASSWORD,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
            description_placeholders=PLACEHOLDERS,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """La chiave non è più valida: chiedine una nuova (o lasciala vuota)."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = (user_input.get(CONF_API_KEY) or "").strip() or None
            data, errors = await _validate(self, _address(entry.data), api_key)
            if data is not None:
                new_data = {k: v for k, v in entry.data.items() if k != CONF_API_KEY}
                if api_key:
                    new_data[CONF_API_KEY] = api_key
                return self.async_update_reload_and_abort(entry, data=new_data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Optional(CONF_API_KEY): PASSWORD}),
            errors=errors,
            description_placeholders=PLACEHOLDERS,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> BinableOptionsFlow:
        return BinableOptionsFlow()


class BinableOptionsFlow(OptionsFlow):
    """Cambia chiave API e frequenza di aggiornamento senza reinstallare."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = (user_input.get(CONF_API_KEY) or "").strip() or None
            if api_key and api_key != entry.data.get(CONF_API_KEY):
                _, errors = await _validate(self, _address(entry.data), api_key)
            if not errors:
                new_data = {k: v for k, v in entry.data.items() if k != CONF_API_KEY}
                if api_key:
                    new_data[CONF_API_KEY] = api_key
                new_options = {
                    CONF_SCAN_INTERVAL_HOURS: int(user_input[CONF_SCAN_INTERVAL_HOURS])
                }
                # Dati e opzioni in un solo aggiornamento: un solo reload, una sola chiamata API.
                self.hass.config_entries.async_update_entry(
                    entry, data=new_data, options=new_options
                )
                return self.async_create_entry(data=new_options)

        schema = vol.Schema(
            {
                vol.Optional(CONF_API_KEY): PASSWORD,
                vol.Required(CONF_SCAN_INTERVAL_HOURS): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_HOURS,
                        max=MAX_SCAN_INTERVAL_HOURS,
                        step=1,
                        unit_of_measurement="h",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
            }
        )
        suggested = {
            CONF_API_KEY: entry.data.get(CONF_API_KEY, ""),
            CONF_SCAN_INTERVAL_HOURS: entry.options.get(
                CONF_SCAN_INTERVAL_HOURS, DEFAULT_SCAN_INTERVAL_HOURS
            ),
        }
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or suggested),
            errors=errors,
            description_placeholders=PLACEHOLDERS,
        )
