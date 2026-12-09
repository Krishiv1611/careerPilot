from unittest import TestCase
from uuid import uuid4

from support import ApiHarness

from models.job_model import Job
from scripts.repair_job_descriptions import repair


class RepairJobDescriptionTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()

    def tearDown(self):
        self.h.close()

    def test_escaped_html_is_converted_and_clean_rows_untouched(self):
        broken = Job(id=str(uuid4()), title="SWE", company="X",
                     description="&lt;p&gt;Hello &amp;amp; welcome&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;/ul&gt;")
        clean = Job(id=str(uuid4()), title="SWE", company="Y", description="Plain text, 3 < 5")
        self.h.db.add_all([broken, clean])
        self.h.db.commit()
        self.assertEqual(1, repair(self.h.db))
        self.h.db.refresh(broken)
        self.h.db.refresh(clean)
        self.assertEqual("Hello & welcome\n- Python", broken.description)
        self.assertEqual("Plain text, 3 < 5", clean.description)
