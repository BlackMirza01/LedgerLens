"""FatturaPA XML → InvoiceExtraction.

Only covers the bits we care about for the MVP (header + body totals + lines).
Namespaces are stripped so both prefixed and bare tags work.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from lxml import etree

from app.schemas import InvoiceExtraction, InvoiceLineExtraction


def _local(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1]
    return tag


def _text(el) -> str:
    if el is None or el.text is None:
        return ""
    return el.text.strip()


def _child(parent, name: str):
    """Direct-or-nested first match by local name under parent."""
    if parent is None:
        return None
    for child in parent.iter():
        if child is parent:
            continue
        if _local(child.tag) == name:
            return child
    return None


def _children(parent, name: str):
    if parent is None:
        return []
    out = []
    for child in parent.iter():
        if child is parent:
            continue
        if _local(child.tag) == name:
            out.append(child)
    return out


def _direct_children(parent, name: str):
    if parent is None:
        return []
    return [c for c in parent if _local(c.tag) == name]


def _float(val: str, default: float = 0.0) -> float:
    if not val:
        return default
    try:
        return float(val.replace(",", "."))
    except ValueError:
        return default


# Invoices come from outside, so never expand entities or touch the network.
_PARSER = etree.XMLParser(
    resolve_entities=False,
    no_network=True,
    load_dtd=False,
    dtd_validation=False,
    huge_tree=False,
)


def parse_fatturapa(path: Path | str) -> InvoiceExtraction:
    tree = etree.parse(str(path), _PARSER)
    root = tree.getroot()

    header = _child(root, "FatturaElettronicaHeader")
    body = _child(root, "FatturaElettronicaBody")

    cedente = _child(header, "CedentePrestatore")
    cessionario = _child(header, "CessionarioCommittente")

    supplier_vat = ""
    id_fisc = _child(cedente, "IdFiscaleIVA")
    if id_fisc is not None:
        supplier_vat = _text(_child(id_fisc, "IdPaese")) + _text(_child(id_fisc, "IdCodice"))
    if not supplier_vat:
        supplier_vat = _text(_child(cedente, "CodiceFiscale"))

    supplier_name = _text(_child(cedente, "Denominazione"))
    if not supplier_name:
        supplier_name = (
            f"{_text(_child(cedente, 'Nome'))} {_text(_child(cedente, 'Cognome'))}".strip()
        )

    customer_vat = ""
    cust_fisc = _child(cessionario, "IdFiscaleIVA")
    if cust_fisc is not None:
        customer_vat = _text(_child(cust_fisc, "IdPaese")) + _text(_child(cust_fisc, "IdCodice"))
    if not customer_vat:
        customer_vat = _text(_child(cessionario, "CodiceFiscale"))

    customer_name = _text(_child(cessionario, "Denominazione"))
    if not customer_name:
        customer_name = (
            f"{_text(_child(cessionario, 'Nome'))} {_text(_child(cessionario, 'Cognome'))}".strip()
        )

    dati_gen = _child(body, "DatiGeneraliDocumento")
    invoice_number = _text(_child(dati_gen, "Numero"))
    currency = _text(_child(dati_gen, "Divisa")) or "EUR"
    date_raw = _text(_child(dati_gen, "Data"))
    invoice_date = date.fromisoformat(date_raw[:10]) if date_raw else None

    total_amount = _float(_text(_child(dati_gen, "ImportoTotaleDocumento")))

    beni = _child(body, "DatiBeniServizi")
    vat_amount = 0.0
    net_amount = 0.0
    for riep in _direct_children(beni, "DatiRiepilogo"):
        net_amount += _float(_text(_child(riep, "ImponibileImporto")))
        vat_amount += _float(_text(_child(riep, "Imposta")))

    if total_amount == 0 and (net_amount or vat_amount):
        total_amount = round(net_amount + vat_amount, 2)

    lines: list[InvoiceLineExtraction] = []
    for det in _direct_children(beni, "DettaglioLinee"):
        desc = _text(_child(det, "Descrizione"))
        qty = _float(_text(_child(det, "Quantita")), 1.0)
        price = _float(_text(_child(det, "PrezzoUnitario")))
        line_tot = _float(_text(_child(det, "PrezzoTotale")))
        if line_tot == 0 and qty and price:
            line_tot = round(qty * price, 2)
        vat_rate = _float(_text(_child(det, "AliquotaIVA")), 22.0)
        line_vat = round(line_tot * vat_rate / 100.0, 2)
        lines.append(
            InvoiceLineExtraction(
                description=desc,
                quantity=qty,
                unit_price=price,
                vat_rate=vat_rate,
                line_total=line_tot,
                line_vat=line_vat,
            )
        )

    return InvoiceExtraction(
        supplier_name=supplier_name,
        supplier_vat=supplier_vat,
        customer_name=customer_name,
        customer_vat=customer_vat,
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        currency=currency,
        net_amount=round(net_amount, 2),
        vat_amount=round(vat_amount, 2),
        total_amount=round(total_amount, 2),
        lines=lines,
        confidence=1.0,
        source_kind="fatturapa",
    )
