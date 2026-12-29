"""
Test cases for NetBox PDU Plugin GraphQL API.

Run inside Docker:
  docker compose exec netbox python manage.py test netbox_pdu_control.tests.test_graphql -v2
"""

from ..models import PDUInlet, PDUOutlet
from ..testing import PluginGraphQLTestCase
from .test_models import create_test_pdu


class ManagedPDUGraphQLTest(PluginGraphQLTestCase):
    """Tests for ManagedPDU GraphQL queries."""

    @classmethod
    def setUpTestData(cls):
        cls.pdu = create_test_pdu()

    def test_query_managed_pdu_list(self):
        self.add_permissions("netbox_pdu_control.view_managedpdu")
        query = """
        query {
            managed_pdu_list {
                id
                vendor
                api_url
            }
        }
        """
        response = self.execute_query(query)
        self.assertIsNone(response.get("errors"))
        self.assertGreaterEqual(len(response["data"]["managed_pdu_list"]), 1)

    def test_query_managed_pdu(self):
        self.add_permissions("netbox_pdu_control.view_managedpdu")
        query = f"query {{ managed_pdu(id: {self.pdu.pk}) {{ id vendor api_url }} }}"
        response = self.execute_query(query)
        self.assertIsNone(response.get("errors"))
        self.assertEqual(response["data"]["managed_pdu"]["id"], str(self.pdu.pk))


class ManagedPDUGraphQLPasswordTest(PluginGraphQLTestCase):
    """api_password is stored in plaintext and must never be readable through GraphQL."""

    PASSWORD = "graphql-must-not-leak-this"

    @classmethod
    def setUpTestData(cls):
        cls.pdu = create_test_pdu(api_password=cls.PASSWORD)
        PDUOutlet.objects.create(managed_pdu=cls.pdu, outlet_number=1)

    def _assert_password_not_exposed(self):
        # The user can read the object itself, so a missing password is not just a permission failure
        response = self.execute_query("query { managed_pdu_list { id api_username } }")
        self.assertIsNone(response.get("errors"))
        self.assertEqual(
            response["data"]["managed_pdu_list"], [{"id": str(self.pdu.pk), "api_username": self.pdu.api_username}]
        )

        queries = {
            "list": "query { managed_pdu_list { api_password } }",
            "detail": f"query {{ managed_pdu(id: {self.pdu.pk}) {{ api_password }} }}",
            "nested": "query { pdu_outlet_list { managed_pdu { api_password } } }",
        }
        for name, query in queries.items():
            with self.subTest(query=name):
                response = self.execute_query(query)
                self.assertNotIn(self.PASSWORD, str(response))
                self.assertIn("Cannot query field 'api_password'", str(response.get("errors")))

    def test_password_not_exposed_to_superuser(self):
        self.client.force_login(self.create_test_user(username="graphql-superuser", is_superuser=True))
        self._assert_password_not_exposed()

    def test_password_not_exposed_to_view_only_user(self):
        self.add_permissions("netbox_pdu_control.view_managedpdu", "netbox_pdu_control.view_pduoutlet")
        self._assert_password_not_exposed()

    def test_password_not_in_schema(self):
        self.add_permissions("netbox_pdu_control.view_managedpdu")
        response = self.execute_query('query { __type(name: "ManagedPDUType") { fields { name } } }')
        self.assertIsNone(response.get("errors"))
        names = {field["name"] for field in response["data"]["__type"]["fields"]}
        self.assertIn("api_username", names)
        self.assertNotIn("api_password", names)


class PDUOutletGraphQLTest(PluginGraphQLTestCase):
    """Tests for PDUOutlet GraphQL queries."""

    @classmethod
    def setUpTestData(cls):
        cls.pdu = create_test_pdu()
        cls.outlet = PDUOutlet.objects.create(
            managed_pdu=cls.pdu,
            outlet_number=1,
            outlet_name="Outlet 1",
        )

    def test_query_outlet_list(self):
        self.add_permissions("netbox_pdu_control.view_pduoutlet")
        query = """
        query {
            pdu_outlet_list {
                id
                outlet_number
                status
            }
        }
        """
        response = self.execute_query(query)
        self.assertIsNone(response.get("errors"))
        self.assertGreaterEqual(len(response["data"]["pdu_outlet_list"]), 1)


class PDUInletGraphQLTest(PluginGraphQLTestCase):
    """Tests for PDUInlet GraphQL queries."""

    @classmethod
    def setUpTestData(cls):
        cls.pdu = create_test_pdu()
        cls.inlet = PDUInlet.objects.create(
            managed_pdu=cls.pdu,
            inlet_number=1,
        )

    def test_query_inlet_list(self):
        self.add_permissions("netbox_pdu_control.view_pduinlet")
        query = """
        query {
            pdu_inlet_list {
                id
                inlet_number
            }
        }
        """
        response = self.execute_query(query)
        self.assertIsNone(response.get("errors"))
        self.assertGreaterEqual(len(response["data"]["pdu_inlet_list"]), 1)
