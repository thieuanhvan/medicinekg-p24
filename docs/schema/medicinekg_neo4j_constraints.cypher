// MedicineKG Neo4j constraints - v20 (03/12/2026, P24 loader fixes: LISTED_IN_BOOK_CHAPTER (XEP_CHUONG_SACH) = Do Tat Loi monograph to book chapter edges moved out of INDICATED_FOR; LISTED_IN_INDEX_GROUP (XEP_NHOM_BANG) = Do Tat Loi table VIII rows moved out of INDICATED_FOR; TMIndication.advice (title clauses opening with khong nen / cho, no HAS_SYMPTOM edge); TMHerb.toxicity_flag (page-anchored, closed cues); tags (thu_y, ngoac_vuong) on TMFormula / TMHerb / TMIndication / TMCondition; TMProhibition.safety_class (an_uong / co_thai / tuong_ky); TMToxicHerbProcessingStep (NDTH preparation steps of toxic herbs)) - v19 (01/10/2026: code values only - indication_role phi_y_te (non-medical use), needs_review phi_y_te and bo_phan (claim of one part of a Do Tat Loi monograph); no column change) - v18 (30/09/2026: ACTS_ON_MERIDIAN (TAC_DONG_KINH) split from ENTERS_MERIDIAN - Hong Nghia tonify / drain / warm / cool lists are an action on the meridian, not an entering claim; ENTERS_MERIDIAN.role = dan_kinh | vao, ACTS_ON_MERIDIAN.role = code list meridian_action; prohibition_type phep_tri) - v17 (22/09/2026: evidence codes exact_name / root_name on NORMALISED_TO; single-word symptom-synonym rules tightened; creation dates kept across runs) - v16 (21/09/2026: manual review of TMConditionStandard - needs_review column (code moh_in: name filled / suspected misprint of the official xls), name whitespace and initial capital normalised with the printed form kept in note as_printed, aliases = other names of the SAME ICD-10 code (not the U group, which mixes sub-codes since v14), STANDARDISED_AS edges to codes retired by Decision 1978 deprecated; v15 20/09/2026 08:58: TMConditionStandard amended by Decision 1978/QD-BYT 2026 - 4,150 rows / 4,145 active U codes, STANDARDISED_AS 3,149, no structural change; v14 19/09/2026 17:10: TMConditionStandard rebuilt from the official Appendix 07 of Decision 7603/QD-BYT 2018 - 4,143 U codes / 464 TM names, STANDARDISED_AS 3,141, no structural change; v13 18/09/2026: 17:05 Do Tat Loi body text complete, 753 monographs DTL_<no> + 927 prescriptions + table IX TMUseTopic, no structural change; 10:10 TMHerbSinoName = Do Tat Loi table VII Sino-Vietnamese herb names with SymMap matches, separate detail table (bridge untouched); domain Shared; 11 TM-only detail tables renamed with the TM prefix; TMCondition.needs_review; TMConditionStandard = MoH U codes (1,118) and TMPatternStandard = coded clinical patterns of Decision 2552/2025 App. I (190), STANDARDISED_AS extended to condition concepts and patterns; edge provenance inherited from the source node; source DTL (Do Tat Loi 2004) table VIII; v12 17/09/2026 20:30 materia-medica layer, header-only: TMHerb.qi_direction / yin_yang, TMFormula.form_code, INTERACTS_WITH (herb-herb), INDICATED_FOR (herb -> printed symptom / condition), SourceSection (verbatim titled passage of any entry); 15:00 column audit against docs.civicdb.org: decided_by/at/note on SourceClaim + Assessment, therapy_interaction_type, Assertion.regulatory_status, description_sources, VARIANT_OF.change_kind, Actor bio/country/coi, MM aliases, Source.doi, pmc_id/open_access, code lists deprecation_reason etc.; 06:40, CIViC-shaped curation: SourceClaim.direction + evidence_level A-E, Assertion, Revision, Comment, curation_status on app-written rows, Actor.kind curator/editor/admin, audit_action accept/reject; v11 16/09 web source; v10 HNTY; v9 (16/09/2026: created_by/created_date, updated_by/updated_date, record_status on every table, Actor, AuditLog; 09:50 TMDiagnosticCategory + CLASSIFIED_AS (MoH QD 2552 App. II diagnostic lists, five phases), MMDisease.parent_id; 11:00 TMFormula.origin_work + form; v8 05:22 physical schema frozen, 06:55 national herb standard). Common label MKG on every node; one specific label per node table.
CREATE CONSTRAINT mkg_node_id_unique IF NOT EXISTS FOR (n:MKG) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmformula_node_id IF NOT EXISTS FOR (n:TMFormula) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmherb_node_id IF NOT EXISTS FOR (n:TMHerb) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmindication_node_id IF NOT EXISTS FOR (n:TMIndication) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmprocedure_node_id IF NOT EXISTS FOR (n:TMProcedure) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmeditorialnote_node_id IF NOT EXISTS FOR (n:TMEditorialNote) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmcondition_node_id IF NOT EXISTS FOR (n:TMCondition) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmpattern_node_id IF NOT EXISTS FOR (n:TMPattern) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmsymptom_node_id IF NOT EXISTS FOR (n:TMSymptom) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmsymptomconcept_node_id IF NOT EXISTS FOR (n:TMSymptomConcept) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmherbconcept_node_id IF NOT EXISTS FOR (n:TMHerbConcept) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmconditionconcept_node_id IF NOT EXISTS FOR (n:TMConditionConcept) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmtheory_node_id IF NOT EXISTS FOR (n:TMTheory) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmmeridian_node_id IF NOT EXISTS FOR (n:TMMeridian) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmsystem_node_id IF NOT EXISTS FOR (n:TMSystem) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmtradition_node_id IF NOT EXISTS FOR (n:TMTradition) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmpractitioner_node_id IF NOT EXISTS FOR (n:TMPractitioner) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmherbstandard_node_id IF NOT EXISTS FOR (n:TMHerbStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmdiagnosticcategory_node_id IF NOT EXISTS FOR (n:TMDiagnosticCategory) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmacupuncturepoint_node_id IF NOT EXISTS FOR (n:TMAcupuncturePoint) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmconditionstandard_node_id IF NOT EXISTS FOR (n:TMConditionStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmpatternstandard_node_id IF NOT EXISTS FOR (n:TMPatternStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmsymptomstandard_node_id IF NOT EXISTS FOR (n:TMSymptomStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmformulastandard_node_id IF NOT EXISTS FOR (n:TMFormulaStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmacupointstandard_node_id IF NOT EXISTS FOR (n:TMAcupointStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmexamfindingstandard_node_id IF NOT EXISTS FOR (n:TMExamFindingStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmtreatmentmethodstandard_node_id IF NOT EXISTS FOR (n:TMTreatmentMethodStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmtechniquestandard_node_id IF NOT EXISTS FOR (n:TMTechniqueStandard) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmusetopic_node_id IF NOT EXISTS FOR (n:TMUseTopic) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tmgroup_node_id IF NOT EXISTS FOR (n:TMGroup) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmdisease_node_id IF NOT EXISTS FOR (n:MMDisease) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmsymptom_node_id IF NOT EXISTS FOR (n:MMSymptom) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmfinding_node_id IF NOT EXISTS FOR (n:MMFinding) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmdrug_node_id IF NOT EXISTS FOR (n:MMDrug) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmchemical_node_id IF NOT EXISTS FOR (n:MMChemical) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmgene_node_id IF NOT EXISTS FOR (n:MMGene) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmprotein_node_id IF NOT EXISTS FOR (n:MMProtein) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmpathway_node_id IF NOT EXISTS FOR (n:MMPathway) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmclinicalevidence_node_id IF NOT EXISTS FOR (n:MMClinicalEvidence) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT mmclinicaltrial_node_id IF NOT EXISTS FOR (n:MMClinicalTrial) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT tcmherbconcept_node_id IF NOT EXISTS FOR (n:TCMHerbConcept) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT correspondence_node_id IF NOT EXISTS FOR (n:Correspondence) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT sourceclaim_node_id IF NOT EXISTS FOR (n:SourceClaim) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT targetclaim_node_id IF NOT EXISTS FOR (n:TargetClaim) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT item_node_id IF NOT EXISTS FOR (n:Item) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT evidencescope_node_id IF NOT EXISTS FOR (n:EvidenceScope) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT transferconditions_node_id IF NOT EXISTS FOR (n:TransferConditions) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT admissibilityverdict_node_id IF NOT EXISTS FOR (n:AdmissibilityVerdict) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT rationale_node_id IF NOT EXISTS FOR (n:Rationale) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT assessment_node_id IF NOT EXISTS FOR (n:Assessment) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT supportpackage_node_id IF NOT EXISTS FOR (n:SupportPackage) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT claimlevel_node_id IF NOT EXISTS FOR (n:ClaimLevel) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT phenotype_node_id IF NOT EXISTS FOR (n:Phenotype) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT assertion_node_id IF NOT EXISTS FOR (n:Assertion) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT actor_node_id IF NOT EXISTS FOR (n:Actor) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT submission_node_id IF NOT EXISTS FOR (n:Submission) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT review_node_id IF NOT EXISTS FOR (n:Review) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT revision_node_id IF NOT EXISTS FOR (n:Revision) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT comment_node_id IF NOT EXISTS FOR (n:Comment) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT sealedartefact_node_id IF NOT EXISTS FOR (n:SealedArtefact) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT organization_node_id IF NOT EXISTS FOR (n:Organization) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT release_node_id IF NOT EXISTS FOR (n:Release) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT sourcesuggestion_node_id IF NOT EXISTS FOR (n:SourceSuggestion) REQUIRE n.node_id IS UNIQUE;
// Relationship types and their allowed end labels (checked by check_physical.py; Neo4j has no relationship-endpoint constraint):
// (:TMFormula)-[:COMPOSED_OF]->(:TMHerb)
// (:TMIndication)-[:TREATED_BY]->(:TMFormula)
// (:TMFormula)-[:VARIANT_OF]->(:TMFormula)
// (:TMFormula|TMEditorialNote)-[:CONTRADICTS]->(:TMFormula|TMIndication)
// (:TMFormula|TMIndication|TMEditorialNote)-[:REFERS_TO]->(:TMFormula|TMIndication|TMEditorialNote)
// (:TMEditorialNote)-[:ANNOTATES]->(:TMHerb)
// (:TMIndication)-[:FOLLOWS_METHOD]->(:TMProcedure)
// (:TMIndication)-[:PART_OF_CHAPTER]->(:TMCondition)
// (:TMPattern)-[:PATTERN_OF]->(:TMCondition)
// (:TMSymptom|TMHerb|TMCondition)-[:NORMALISED_TO]->(:TMSymptomConcept|TMHerbConcept|TMConditionConcept)
// (:TMIndication|TMPattern)-[:HAS_SYMPTOM]->(:TMSymptom)
// (:TMHerbConcept)-[:SUBSTITUTE_FOR]->(:TMHerbConcept)
// (:TMHerb)-[:ENTERS_MERIDIAN]->(:TMMeridian)
// (:TMHerb)-[:ACTS_ON_MERIDIAN]->(:TMMeridian)
// (:TMHerb)-[:INTERACTS_WITH]->(:TMHerb)
// (:TMHerb)-[:INDICATED_FOR]->(:TMSymptom|TMCondition)
// (:TMHerb)-[:LISTED_IN_BOOK_CHAPTER]->(:TMCondition)
// (:TMHerb)-[:LISTED_IN_INDEX_GROUP]->(:TMCondition)
// (:TMHerbConcept|TMConditionConcept|TMPattern|TMSymptomConcept|TMFormula|TMAcupuncturePoint|TMProcedure)-[:STANDARDISED_AS]->(:TMHerbStandard|TMConditionStandard|TMPatternStandard|TMSymptomStandard|TMFormulaStandard|TMAcupointStandard|TMExamFindingStandard|TMTreatmentMethodStandard)
// (:TMMeridian|TMPattern|TMHerb|TMCondition|TMSymptom|TMFormula|TMDiagnosticCategory)-[:CLASSIFIED_AS]->(:TMDiagnosticCategory)
// (:TMHerb)-[:TAGGED_WITH]->(:TMUseTopic)
// (:TMHerbConcept|TMFormula|TMCondition|TMPattern)-[:IN_GROUP]->(:TMGroup)
// (:TMFormulaStandard)-[:HAS_INGREDIENT]->(:TMHerbStandard)
// (:Correspondence)-[:SUBJECT]->(:TMHerb|TMPattern|TMCondition|TMSymptomConcept|TMHerbConcept|TMConditionConcept)
// (:Correspondence)-[:OBJECT]->(:TCMHerbConcept|MMDisease|MMSymptom|MMFinding|MMDrug)
// (:Item)-[:HAS_CORRESPONDENCE]->(:Correspondence)
// (:Item)-[:HAS_SOURCE_CLAIM]->(:SourceClaim)
// (:Item)-[:HAS_TARGET_CLAIM]->(:TargetClaim)
// (:SourceClaim)-[:ASSERTED_IN]->(:TMFormula|TMIndication|TMCondition|TMPattern|TMHerb|TMTheory)
// (:SourceClaim)-[:HAS_SCOPE]->(:EvidenceScope)
// (:TargetClaim)-[:ABOUT]->(:TCMHerbConcept|MMDisease|MMSymptom|MMFinding|MMDrug)
// (:Item)-[:ASSESSED_BY]->(:Assessment)
// (:Assessment)-[:HAS_CONDITIONS]->(:TransferConditions)
// (:Assessment)-[:HAS_RATIONALE]->(:Rationale)
// (:Assessment)-[:BY]->(:Actor)
// (:Item)-[:HAS_SUPPORT]->(:SupportPackage)
// (:Correspondence)-[:COUNTER]->(:Correspondence)
// (:TargetClaim)-[:HAS_LEVEL]->(:ClaimLevel)
// (:SupportPackage)-[:CITES]->(:MMClinicalEvidence)
// (:Assertion)-[:CONCLUDES]->(:Correspondence)
// (:Assertion)-[:DRAWS_ON]->(:Assessment)
// (:Assertion)-[:SIGNED_BY]->(:Actor)
// (:Assertion)-[:SUPPORTED_BY]->(:SourceClaim)
// (:TMHerbConcept)-[:TESTED_IN]->(:MMClinicalTrial)
// (:Actor)-[:MEMBER_OF]->(:Organization)
// Detail tables (TMProhibition, TMDose, TMProcedureStep, ...) are shipped as CSV (neo4j/detail/) and not loaded as nodes in this release; keys: id / formula_id / condition_id.
