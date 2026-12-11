# Akademik güvenilirlik tasarımı

## Başlangıç incelemesi

| Mevcut mekanizma | Risk veya açık | Geliştirme |
| --- | --- | --- |
| Aşama dosyaları, SHA-256 ve öğrenci onayı | Bir dosyanın varlığı akademik katkıyı veya onaylayan kişinin kimliğini kanıtlamıyor. | Sürümle ilişkilendirilen katkı olayları, insan inceleme kaydı ve son teslim denetimi. |
| Yayımlanmış oranlar ve Word aday eşlemesi | Genel tezde kaynak kimliği, yayının durumu ve iddiaya destek ayrı ölçülmüyor. | Var olan TSV kaynak ve iddia matrisini yeniden kullan. Akademik kayıt, yayın durumu ve içerik desteği için ayrı kanıt iste. |
| Tez yazarı ve hakem | Üretim desteğinin sınırı ve yapay zekâ kullanım izi yeterince açık değildi. | Yazım desteğini öğrenci taslağıyla sınırla. Salt okuma etik rolünü bağımsız aşamaya bağla. |
| Biçim profili | Kurumun politika kaynağı ve araştırma izinleri makinece izlenmiyordu. | Yerel kılavuz, sürüm ve sayfa kanıtı, doğrulanmış karar ve kullanım kapsamı. |
| Tezlerim, SQLite, sahip denetimi | Danışman yetkisi ve etik görünüm eksik. | Mevcut hesap, oturum ve sürüm altyapısında dar erişim. |
| Aday Word dışa aktarımı | Tez dosyasıyla sınırlıydı. | Tek etik rapor modelinden Word ve PDF. |

Uygulama sırası kaynak ve etik denetimi, katkı ve beyan, kurum ve araştırma kayıtları, dosya güvenliği, arayüz ve rapor, ardından kabul testleridir. ANEW'deki görev ayrılığı ve dosya özetiyle teslim korunur. Veri modeli yerel çalışma alanı ve mevcut Tezlerim sunucusunu kullanır.

## Kabul ölçütleri

| Ölçüt | Tekrarlanabilir kanıt |
| --- | --- |
| Var olmayan, yanlış veya geri çekilmiş kaynak nihai kullanımı durdurur. Servis hatası başarıya çevrilmez. | `test_missing_false_doi_and_retracted_sources`, `test_retraction_mismatch_not_found_and_service_failure`. |
| DOI eşleşmesi ilgisiz iddiayı doğrulamaz. Sayfa ve atıf eksikleri görünür. | `test_metadata_cannot_prove_an_unrelated_claim_or_missing_quote_location`, `test_quotes_and_bibliography_are_flagged_without_fake_score`. |
| Veri kaynağı, öğrenci katkısı, beyan ve kurum kararı eksikse yeni onay durur. | `test_synthetic_data_permission_and_tampered_document`, `test_student_contributions_cannot_be_replaced_by_approval`, `test_false_ai_declaration_and_restricted_policy`. |
| Bağımsız değerlendirme güncel adayla eşleşir. Kritik rapor ve sahte danışman kaydı nihai kararı durdurur. | `test_new_thesis_final_gate_and_stale_candidate`, `test_review_identity_critical_finding_and_fake_advisor_approval`. |
| Kayıt yalnız sahibine ve tanımlı kapsamda danışmana görünür. Yetki kalkınca erişim durur. Yüklenen talimatlar veri olarak kalır. | `test_advisor_requires_grant_cannot_download_raw_and_cannot_approve_stale_revision`, `test_private_document_upload_and_safe_report_exports`, `test_guide_is_untrusted_local_data_and_active_content_is_rejected`. |
| Eksik inceleme raporda görünür. PDF ve Word aynı kayıtları yansıtır. Eski onaylı teslimler korunur. | `test_word_pdf_and_incomplete_report`, `test_delivery_reuses_approved_candidate_and_preserves_previous_output`, `test_delivery_report_checks_hash_guide_page_coverage_and_open_findings`. |

`python -m thesiscreator check` birim, WSGI ve teslim senaryolarını çalıştırır. Lisanslı tarama, kurumsal kimlik doğrulama ve kurum üretim ortamı ayrı yetki gerektirir. Bu test düzeninde metadata servis yanıtları kontrollü örneklerle sınanır, gerçek bir tezin bilimsel yeterliliği test puanıyla belirlenmez.
