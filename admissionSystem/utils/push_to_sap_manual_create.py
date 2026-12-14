import requests
from requests.auth import HTTPBasicAuth
import xml.etree.ElementTree as ET
from datetime import datetime

def push_to_sap_manual_create(voucher_type, voucher_no, city, amount, form_no, costcenter, cnic, name, camppaign_name, payment_date,bp_no):
    BASE_URL = "http://feesystem.bzu.edu.pk:8000/sap/opu/odata/sap/ZPAYMENTPOSTING_SRV/paymentSet"
    TOKEN_URL = "http://feesystem.bzu.edu.pk:8000/sap/opu/odata/sap/ZPAYMENTPOSTING_SRV"
    
    # Prepare data
    paymentId = str(voucher_no).zfill(20)
    bpno = str(bp_no).zfill(10)
    payment_date_clean = str(payment_date).split('+')[0]   # removes '+00'
    dt = datetime.strptime(payment_date_clean, "%Y-%m-%d %H:%M:%S.%f")
    tras_date = dt.strftime("%Y%m%d")
    amount = float(amount)
    name = name[:25] if len(name) > 25 else name
    
    # Basic Auth credentials
    username = "BZU_INTEG"
    password = "bzu@786@welcome"

    # Create a session
    session = requests.Session()
    session.auth = HTTPBasicAuth(username, password)

    # Placeholder to fetch CSRF token
    csrf_token = "fetch"
    headers = {
        "Content-Type": "application/json",
        "x-csrf-token": csrf_token,
    }

    # Payload for POST request
    payload = {
        "Costcenter":costcenter,
        "Cnic": cnic,
        "Name": name,
        "City": city,
        "Bpno":bpno,  # Sample business partner number
        "PaymentId": paymentId,
        "Url": "",
        "VoucherType": voucher_type,
        "Amount": str(float(amount)),
        "Status": "",
        "TranNode": "",
        "Voucher": "1000000001",
        "TranId": camppaign_name[:15] if len(camppaign_name) > 15 else camppaign_name,
        "TranDate": tras_date,
    }
    print(payload)
    # return {"success": True} 
    try:
        # Step 1: Get the CSRF token using Basic Auth with session
        response = session.get(TOKEN_URL, headers=headers)

        if response.status_code == 200:
            csrf_token = response.headers.get("x-csrf-token")
            print(f"CSRF Token: {csrf_token}")
            post_headers = {
                "Content-Type": "application/json",
                "x-csrf-token": csrf_token,
            }

            # Step 2: Send the payment data using the same session (session persists auth and cookies)
            response = session.post(BASE_URL, headers=post_headers, json=payload)

            if response.status_code == 201:
                # Parse the XML response
                tree = ET.ElementTree(ET.fromstring(response.content))
                root = tree.getroot()

                # Extract relevant data from XML
                city = root.find(".//d:City", namespaces={"d": "http://schemas.microsoft.com/ado/2007/08/dataservices"}).text
                status = root.find(".//d:Status", namespaces={"d": "http://schemas.microsoft.com/ado/2007/08/dataservices"}).text
                returned_payment_id = root.find(".//d:PaymentId", namespaces={"d": "http://schemas.microsoft.com/ado/2007/08/dataservices"}).text

                if status == "1" and "successfully" in city and returned_payment_id == paymentId:
                    return {"success": True, "message": city}
                else:
                    return {"success": False, "error": f"Failed with status {status}, city message: {city}, PaymentId mismatch"}
            else:
                return {"success": False, "error": f"API returned status code {response.status_code}, {response.text}"}
        else:
            return {"success": False, "error": f"Failed to fetch CSRF token. Status code: {response.status_code}, {response.text}"}

    except requests.exceptions.RequestException as e:
        return {"success": False, "error": f"An error occurred: {str(e)}"}
