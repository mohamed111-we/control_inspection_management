from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError, AccessError
from odoo.tests import tagged
from unittest.mock import patch


@tagged('post_install', '-at_install', 'inspection_visit_email')
class TestInspectionVisit(TransactionCase):

    def setUp(self):
        super(TestInspectionVisit, self).setUp()

        self.inspection_manager_group = self.env.ref('control_inspection_management.group_inspection_manager')
        self.mail_template_group = self.env.ref('base.group_system')

        self.user = self.env['res.users'].create({
            'name': 'Test User',
            'login': 'testuser@example.com',
            'email': 'testuser@example.com',
            'groups_id': [
                (4, self.inspection_manager_group.id),
                (4, self.mail_template_group.id),
            ],
        })

        self.target_entity = self.env['res.partner'].create({
            'name': 'Test Entity',
            'email': 'entity@example.com',
            'contact_address': '123 Test Street',
        })

        self.attachment = self.env['ir.attachment'].create({
            'name': 'test.pdf',
            'datas': 'test_data',
            'res_model': 'inspection.visit',
        })

        self.inspection_visit = self.env['inspection.visit'].create({
            'target_entity': self.target_entity.id,
            'start_date': '2025-09-09 10:00:00',
            'end_date': '2025-09-09 10:00:00',
            'attachment_ids': [(4, self.attachment.id)],
            'status': 'new',
            'name': '123 Test Street',
        })

    # done test
    @patch('odoo.addons.mail.models.mail_template.MailTemplate.send_mail')
    def test_1_action_send_email_success(self, mock_send_mail):
        mock_send_mail.return_value = True

        result = self.inspection_visit.with_user(self.user).action_send_email()


        self.assertTrue(mock_send_mail.called, "Email sending should be triggered")
        self.assertEqual(result['params']['title'], 'Success', "Should return success notification")
        self.assertEqual(result['params']['message'], 'Report sent successfully!',
                         "Should return correct success message")

        messages = self.inspection_visit.message_ids
        self.assertTrue(messages, "A message should be posted")
        self.assertIn(f"Email sent to {self.target_entity.email}", messages[0].body,
                      "Message should contain email sent confirmation")

    # done test
    def test_2_action_send_email_missing_target_email(self):
        self.target_entity.email = False

        with self.assertRaises(UserError) as context:
            self.inspection_visit.with_user(self.user).action_send_email()

        self.assertEqual(
            str(context.exception),
            "Target entity email is required",
            "Should raise UserError for missing target entity email"
        )

    # done 3
    def test_3_action_send_email_missing_user_email(self):
        self.user.email = False

        with self.assertRaises(UserError) as context:
            self.inspection_visit.with_user(self.user).action_send_email()

        self.assertEqual(
            str(context.exception),
            "Your user account does not have an email address. Please add an email address to your user profile before sending the email.",
            "Should raise UserError for missing user email"
        )

