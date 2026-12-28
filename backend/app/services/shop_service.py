from __future__ import annotations

from typing import Optional

from app.repositories.base import (
    InvalidPackingError,
    ShopRepository,
    compute_packing_for_line,
    normalize_unit,
)
from app.schemas import (
    CalculatedPackingLine,
    InventoryItem,
    OrderLineInput,
    ParsedVoiceCommand,
    VoiceParseResponse,
)


class ShopService:
    """Deterministic catalog validation, packing preview, and stock checks for Kisan AI."""

    def __init__(self, repo: ShopRepository) -> None:
        self.repo = repo

    def enrich_proposal(
        self,
        parsed: ParsedVoiceCommand,
        parse_latency_ms: int,
        model_used: str,
    ) -> VoiceParseResponse:
        active_items = self.repo.list_inventory(include_inactive=False)
        active_by_sku = {item.sku: item for item in active_items}
        warnings: list[str] = []
        unsupported_items: list[str] = []
        packing_preview: list[CalculatedPackingLine] = []
        stock_enquiry_items: list[InventoryItem] = []
        proposed_total: Optional[float] = 0.0
        has_unpriced = False

        if parsed.intent == "check_stock":
            requested_skus = [line.sku for line in parsed.items if line.sku in active_by_sku]
            if requested_skus:
                stock_enquiry_items = [active_by_sku[sku] for sku in dict.fromkeys(requested_skus)]
            else:
                stock_enquiry_items = active_items
            for line in parsed.items:
                if line.sku not in active_by_sku:
                    unsupported_items.append(line.item_name)
            return VoiceParseResponse(
                parsed=parsed,
                parse_latency_ms=parse_latency_ms,
                model_used=model_used,
                stock_warnings=warnings,
                unsupported_items=unsupported_items,
                packing_preview=[],
                stock_enquiry_items=stock_enquiry_items,
                proposed_total_inr=None,
            )

        for line in parsed.items:
            inv = active_by_sku.get(line.sku)
            if not inv:
                unsupported_items.append(line.item_name)
                warnings.append(
                    f"Unsupported product '{line.item_name}': not in the active shop catalog."
                )
                continue

            # Canonicalize gram -> kg when catalog SKU is tracked in kg (e.g. 500 g -> 0.5 kg)
            norm_line_unit = normalize_unit(line.unit)
            effective_qty = line.quantity
            if norm_line_unit == "g" and inv.unit.strip().lower() == "kg":
                effective_qty = round(line.quantity / 1000.0, 3)

            if inv.unit_price_inr is None:
                has_unpriced = True
            elif not has_unpriced and proposed_total is not None:
                proposed_total += inv.unit_price_inr * effective_qty

            if parsed.intent == "create_order" and inv.stock_qty < effective_qty:
                warnings.append(
                    f"Low stock for {inv.name_en}: requested {effective_qty} {inv.unit}, "
                    f"only {inv.stock_qty} {inv.unit} available."
                )

            try:
                calc = compute_packing_for_line(
                    inv,
                    OrderLineInput(
                        sku=inv.sku,
                        item_name=inv.name_en,
                        quantity=effective_qty,
                        unit=inv.unit,
                        pack_size_g=line.pack_size_g,
                        is_bulk=line.is_bulk,
                    ),
                )
                packing_preview.append(
                    CalculatedPackingLine(
                        sku=calc.sku,
                        item_name=calc.item_name,
                        quantity=calc.quantity,
                        unit=calc.unit,
                        pack_size_g=calc.pack_size_g,
                        is_bulk=calc.is_bulk,
                        packet_count=calc.packet_count,
                        packing_summary=calc.packing_summary or "",
                    )
                )
            except InvalidPackingError as exc:
                warnings.append(str(exc))

        if unsupported_items:
            parsed = parsed.model_copy(update={"needs_clarification": True})

        return VoiceParseResponse(
            parsed=parsed,
            parse_latency_ms=parse_latency_ms,
            model_used=model_used,
            stock_warnings=warnings,
            unsupported_items=unsupported_items,
            packing_preview=packing_preview,
            stock_enquiry_items=[],
            proposed_total_inr=None if has_unpriced or not parsed.items else round(proposed_total or 0.0, 2),
        )
