import json
import os
from typing import Any, Optional, Tuple

import httpx
import streamlit as st


DEFAULT_API_URL = os.environ.get("WIREMIT_API_URL", "http://localhost:8000")
STATUSES = ("PENDING", "PAID", "FAILED", "CANCELLED")


def api_request(
    method: str,
    api_url: str,
    path: str,
    *,
    payload: Optional[dict] = None,
    params: Optional[dict] = None,
) -> Tuple[Optional[Any], Optional[str]]:
    try:
        response = httpx.request(
            method,
            "{}{}".format(api_url.rstrip("/"), path),
            json=payload,
            params=params,
            timeout=5.0,
        )
    except httpx.RequestError as error:
        return None, "Could not reach the API at {}: {}".format(api_url, error)

    try:
        body = response.json()
    except ValueError:
        body = response.text

    if response.is_error:
        detail = body.get("detail", body) if isinstance(body, dict) else body
        if isinstance(detail, (dict, list)):
            detail = json.dumps(detail)
        return None, "API returned {}: {}".format(response.status_code, detail)
    return body, None


def main() -> None:
    st.set_page_config(page_title="Wiremit Transfers", page_icon="💸")
    st.title("Wiremit Transfers")
    st.caption("Create transfers and view transfer details through the Wiremit API.")

    api_url = st.sidebar.text_input("API base URL", value=DEFAULT_API_URL).strip()
    if not api_url:
        st.error("Enter the base URL for the Wiremit API.")
        return

    if st.sidebar.button("Check API connection"):
        health, error = api_request("GET", api_url, "/health")
        if error:
            st.sidebar.error(error)
        elif health and health.get("status") == "ok":
            st.sidebar.success("API is available.")
        else:
            st.sidebar.error("The API returned an unexpected health response.")

    customers_response, customers_error = api_request("GET", api_url, "/customers")
    customers = []
    if customers_error is None:
        if isinstance(customers_response, list):
            customers = customers_response
        else:
            customers_error = "The API returned an unexpected customer list."

    customer_by_id = {customer["id"]: customer for customer in customers}
    customer_ids = list(customer_by_id)

    def customer_label(customer_id: int) -> str:
        customer = customer_by_id[customer_id]
        return "{} ({})".format(customer["name"], customer["email"])

    create_tab, pending_tab, transfers_tab = st.tabs(
        ("Create transfer", "Approve or cancel", "View transfers")
    )

    with create_tab:
        st.subheader("Create a transfer")
        if customers_error:
            st.error(customers_error)
        elif not customer_ids:
            st.info("No customers are available.")
        else:
            customer_id = st.selectbox(
                "Customer name",
                customer_ids,
                format_func=customer_label,
                key="create_customer_id",
            )
            recipients = customer_by_id[customer_id]["recipients"]
            recipient_by_id = {
                recipient["id"]: recipient for recipient in recipients
            }

            if not recipient_by_id:
                st.info("This customer has no saved recipients.")

            with st.form("create_transfer"):
                if recipient_by_id:
                    recipient_id = st.selectbox(
                        "Recipient name",
                        list(recipient_by_id),
                        format_func=lambda recipient_id: recipient_by_id[
                            recipient_id
                        ]["name"],
                    )
                else:
                    recipient_id = None

                amount = st.number_input(
                    "Amount (USD)",
                    min_value=10.00,
                    max_value=1000.00,
                    value=10.00,
                    step=0.01,
                    format="%.2f",
                )
                submitted = st.form_submit_button(
                    "Create pending transfer",
                    disabled=recipient_id is None,
                )

            if submitted and customer_id is not None and recipient_id is not None:
                transfer, error = api_request(
                    "POST",
                    api_url,
                    "/transfers",
                    payload={
                        "customerId": int(customer_id),
                        "recipientId": int(recipient_id),
                        "amount": amount,
                    },
                )
                if error:
                    st.error(error)
                else:
                    st.success("Transfer created.")
                    st.json(transfer)

    with pending_tab:
        st.subheader("Pending transfers")
        if customers_error:
            st.error(customers_error)
        elif not customer_ids:
            st.info("No customers are available.")
        else:
            pending_customer_id = st.selectbox(
                "Customer name",
                customer_ids,
                format_func=customer_label,
                key="pending_customer_id",
            )
            pending_transfers, error = api_request(
                "GET",
                api_url,
                "/customers/{}/transfers".format(int(pending_customer_id)),
                params={"status": "PENDING"},
            )
            if error:
                st.error(error)
            elif not pending_transfers:
                st.info("This customer has no pending transfers.")
            else:
                for transfer in pending_transfers:
                    details, approve_button, cancel_button = st.columns(
                        (4, 1, 1)
                    )
                    with details:
                        st.markdown(
                            "**Transfer #{}** - {} to {}".format(
                                transfer["id"],
                                transfer["customerName"],
                                transfer["recipientName"],
                            )
                        )
                        st.caption(
                            "Amount: ${:.2f} | Fee: ${:.2f} | Total: ${:.2f}".format(
                                transfer["amount"],
                                transfer["fee"],
                                transfer["total"],
                            )
                        )
                    with approve_button:
                        if st.button(
                            "Approve",
                            key="approve_{}".format(transfer["id"]),
                            use_container_width=True,
                        ):
                            updated, action_error = api_request(
                                "PATCH",
                                api_url,
                                "/transfers/{}/approve".format(transfer["id"]),
                            )
                            if action_error:
                                st.error(action_error)
                            else:
                                st.success(
                                    "Transfer #{} approved.".format(updated["id"])
                                )
                                st.rerun()
                    with cancel_button:
                        if st.button(
                            "Cancel",
                            key="cancel_{}".format(transfer["id"]),
                            use_container_width=True,
                        ):
                            updated, action_error = api_request(
                                "PATCH",
                                api_url,
                                "/transfers/{}/cancel".format(transfer["id"]),
                            )
                            if action_error:
                                st.error(action_error)
                            else:
                                st.success(
                                    "Transfer #{} canceled.".format(updated["id"])
                                )
                                st.rerun()
                    st.divider()

    with transfers_tab:
        st.subheader("View customer transfers")
        if customers_error:
            st.error(customers_error)
        elif not customer_ids:
            st.info("No customers are available.")
        else:
            with st.form("view_customer_transfers"):
                history_customer_id = st.selectbox(
                    "Customer name",
                    customer_ids,
                    format_func=customer_label,
                    key="history_customer_id",
                )
                status = st.selectbox("Status filter", ("All",) + STATUSES)
                history_submitted = st.form_submit_button("View customer transfers")

            if history_submitted and history_customer_id is not None:
                params = {} if status == "All" else {"status": status}
                transfers, error = api_request(
                    "GET",
                    api_url,
                    "/customers/{}/transfers".format(int(history_customer_id)),
                    params=params,
                )
                if error:
                    st.error(error)
                elif transfers:
                    display_columns = (
                        "id",
                        "customerName",
                        "recipientName",
                        "amount",
                        "fee",
                        "total",
                        "status",
                        "createdAt",
                    )
                    st.dataframe(
                        [
                            {
                                column: transfer[column]
                                for column in display_columns
                            }
                            for transfer in transfers
                        ],
                        hide_index=True,
                    )
                else:
                    st.info("This customer has no matching transfers.")


if __name__ == "__main__":
    main()
