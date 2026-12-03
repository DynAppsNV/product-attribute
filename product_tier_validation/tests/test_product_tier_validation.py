# Copyright 2021 Open Source Integrators
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("-at_install", "post_install")
class TestProductTierValidation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        group_ids = cls.env.ref("base.group_system").ids
        cls.test_user_1 = cls.env["res.users"].create(
            {
                "name": "John",
                "login": "test1",
                "group_ids": [(6, 0, group_ids)],
                "email": "test@examlple.com",
            }
        )

        cls.tier_def_obj = cls.env["tier.definition"]
        cls.normal_state = cls.env.ref("product_state.product_state_sellable")
        cls.draft_state = cls.env.ref("product_state.product_state_draft")

    def test_tier_validation_model_name(self):
        self.assertIn(
            "product.template", self.tier_def_obj._get_tier_validation_model_names()
        )

    def test_validation_product_template(self):
        product = self.env["product.template"].create(
            {
                "name": "Product for test",
                "list_price": 120.00,
            }
        )
        product.request_validation()
        product.with_user(self.test_user_1).validate_tier()
        product.write({"product_state_id": self.normal_state.id})
        self.assertEqual(product.state, self.normal_state.code)

    def _create_product_under_validation(self):
        self.env.ref("product_tier_validation.product_tier_definition").write(
            {
                "active": True,
                "review_type": "individual",
                "reviewer_id": self.test_user_1.id,
            }
        )
        return self.env["product.template"].create(
            {"name": "Product for test", "product_state_id": self.draft_state.id}
        )

    def test_validation_buttons_on_product_form(self):
        arch = self.env["product.template"].get_view(view_type="form")["arch"]
        if isinstance(arch, bytes):
            arch = arch.decode()
        for button in ("request_validation", "validate_tier", "reject_tier"):
            self.assertIn(f'name="{button}"', arch)

    def test_sellable_needs_approval(self):
        product = self._create_product_under_validation()
        self.assertTrue(product.need_validation)
        with self.assertRaises(ValidationError):
            product.write({"product_state_id": self.normal_state.id})
        product.request_validation()
        product.with_user(self.test_user_1).validate_tier()
        self.assertEqual(product.validation_status, "validated")
        # need_validation has no dependencies: in the UI the approval and the
        # state change are separate requests, each with a fresh cache.
        product.invalidate_recordset(["need_validation"])
        product.write({"product_state_id": self.normal_state.id})
        self.assertEqual(product.state, self.normal_state.code)

    def test_rejected_product_stays_in_development(self):
        product = self._create_product_under_validation()
        product.request_validation()
        product.with_user(self.test_user_1).reject_tier()
        self.assertEqual(product.validation_status, "rejected")
        with self.assertRaises(ValidationError):
            product.write({"product_state_id": self.normal_state.id})
        self.assertEqual(product.state, self.draft_state.code)
