import requests
import xml.etree.ElementTree as ET
from requests.auth import HTTPBasicAuth

def bp_creation(student_data):
    BASE_URL = "http://feesystem.bzu.edu.pk:8000/sap/opu/odata/sap/ZBZU_BP_CREATION_SRV/bp_creationSet"
    TOKEN_URL = "http://feesystem.bzu.edu.pk:8000/sap/opu/odata/sap/ZBZU_BP_CREATION_SRV"

    username = "BZU_INTEG"
    password = "bzu@786@welcome"

    session = requests.Session()
    session.auth = HTTPBasicAuth(username, password)

    headers = {
        "Content-Type": "application/json",
        "x-csrf-token": "fetch"
    }

    try:
        # Step 1: Get CSRF token
        response = session.get(TOKEN_URL, headers=headers)
        response.raise_for_status()
        csrf_token = response.headers.get("x-csrf-token")

        if not csrf_token:
            return {"success": False, "error": "Failed to retrieve CSRF token"}

        # Step 2: Prepare POST payload
        payload = {
            "Gender": student_data.get("Gender"),
            "StudCnic": student_data.get("StudCnic"),
            "StudName": student_data.get("StudName"),
            "FatherName": student_data.get("FatherName"),
            "FatherCnic": student_data.get("FatherCnic"),
            "RegName": student_data.get("RegName"),
            "RollNo": student_data.get("RollNo"),
            "Adress": student_data.get("Adress")[:10],
            "StudCont": student_data.get("StudCont"),
            "FathCont": student_data.get("FathCont"),
            "StudEmail": student_data.get("StudEmail")[:24],
            "Session": student_data.get("Session"),
            "Status": student_data.get("Status", ""),
            "BpCreated": student_data.get("BpCreated", ""),
            "StatusTxt": student_data.get("StatusTxt", "")
        }

        post_headers = {
            "Content-Type": "application/json",
            "x-csrf-token": csrf_token
        }

        # Step 3: POST to SAP
               # Step 3: POST to SAP
        response = session.post(BASE_URL, headers=post_headers, json=payload)
        print(payload)
        print("Response Text:", response.text)  # For debug

        try:
            root = ET.fromstring(response.content)
        except ET.ParseError:
            return {"success": False, "error": "Response received, but XML parsing failed"}

        namespaces = {
            'atom': 'http://www.w3.org/2005/Atom',
            'm': 'http://schemas.microsoft.com/ado/2007/08/dataservices/metadata',
            'd': 'http://schemas.microsoft.com/ado/2007/08/dataservices'
        }

        properties = root.find('.//m:properties', namespaces)
        if properties is not None:
            status_elem = properties.find('d:Status', namespaces)
            status_txt_elem = properties.find('d:StatusTxt', namespaces)
            bp_created_elem = properties.find('d:BpCreated', namespaces)
            id_elem = root.find('.//atom:id', namespaces)

            bp_number = None
            if id_elem is not None and "'" in id_elem.text:
                bp_number = id_elem.text.split("'")[1]

            status_text = status_elem.text if status_elem is not None else 'N/A'
            status_txt = status_txt_elem.text if status_txt_elem is not None else 'N/A'
            bp_created = bp_created_elem.text if bp_created_elem is not None else None
            print("sRAU",status_text)
            if response.status_code == 201 and status_txt == "Bp Created Successfully" or status_txt == "CNIC already exit":
                return {
                    "success": True,
                    "bp_no": bp_created,
                    "message": status_txt
                }
            else:
                return {
                    "success": False,
                    "error": f"Status: Bp is not created "
                }

        return {"success": False, "error": "Missing properties in XML response"}
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": f"Request error: {str(e)}"}
    except Exception as e:
        return {"success": False, "error": f"Unhandled error: {str(e)}"}

