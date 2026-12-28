import copy,json,tempfile,unittest
from pathlib import Path
from contracts import validate_records,adapt_html,run
from capture import read_bytes,safe_file,MAX_BYTES
ROOT=Path(__file__).resolve().parents[1]
class ContractTests(unittest.TestCase):
 def setUp(self):
  self.schema=json.loads((ROOT/'record.schema.json').read_text())
  self.good={'id':'LAB-201','title':'Lens room','category':'optics','capacity':3,'retired_at':None}
 def validate(self,record):return validate_records([{'record':record,'provenance':{'source_url':'https://example.test/lab'}}],self.schema)
 def test_valid_nullable_record(self):self.assertEqual(self.validate(self.good)['summary']['accepted'],1)
 def test_required_null_are_different(self):
  del self.good['retired_at'];self.assertEqual(self.validate(self.good)['rejected'][0]['errors'][0]['validator'],'required')
 def test_numeric_text_not_coerced_by_validator(self):
  self.good['capacity']='3';self.assertEqual(self.validate(self.good)['rejected'][0]['errors'][0]['validator'],'type')
 def test_boolean_not_integer(self):
  self.good['capacity']=True;self.assertEqual(self.validate(self.good)['summary']['rejected'],1)
 def test_unknown_enum_rejected(self):
  self.good['category']='chemistry';self.assertEqual(self.validate(self.good)['rejected'][0]['errors'][0]['validator'],'enum')
 def test_extra_property_rejected_and_preserved(self):
  self.good['unplanned']='keep';r=self.validate(self.good);self.assertEqual(r['rejected'][0]['candidate']['record']['unplanned'],'keep')
 def test_date_format_checked(self):
  self.good['retired_at']='2026-02-30';self.assertEqual(self.validate(self.good)['rejected'][0]['errors'][0]['validator'],'format')
 def test_candidate_unchanged(self):
  original=copy.deepcopy(self.good);self.validate(self.good);self.assertEqual(self.good,original)
 def test_adapter_only_explicit_decimal_conversion(self):
  r=adapt_html('<article class="record"><b data-field="capacity">many</b><i data-field="retired_at" data-null="true"></i></article>','https://example.test/x')
  self.assertEqual(r[0]['record'],{'capacity':'many','retired_at':None})
 def test_original_demo_counts(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=run(ROOT/'fixtures/manifest.json',ROOT/'record.schema.json',Path(tmp)/'report')
   self.assertEqual(r['summary'],{'candidates':4,'accepted':2,'rejected':2});self.assertEqual(r['status'],'review')
 def test_external_references_blocked_without_retrieval(self):
  with self.assertRaisesRegex(ValueError,'external schema references'):
   validate_records([{'record':self.good,'provenance':{}}],{'$ref':'https://example.test/remote-schema'})
 def test_local_schema_reference_still_works(self):
  schema={'$defs':{'record':self.schema},'$ref':'#/$defs/record'}
  self.assertEqual(validate_records([{'record':self.good,'provenance':{}}],schema)['summary']['accepted'],1)
 def test_invalid_schema_rejected(self):
  from jsonschema.exceptions import SchemaError
  with self.assertRaises(SchemaError):validate_records([{'record':{},'provenance':{}}],{'type':'invented'})
 def test_input_limits_and_path_traversal(self):
  with self.assertRaises(ValueError):validate_records([],self.schema)
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'large';p.write_bytes(b'x'*(MAX_BYTES+1))
   with self.assertRaises(ValueError):read_bytes(p)
   with self.assertRaises(ValueError):safe_file(tmp,'../escape')
if __name__=='__main__':unittest.main()
