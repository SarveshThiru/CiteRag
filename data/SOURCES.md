# Corpus sources

Corpus: 320 pages from the PostgreSQL 16 documentation.
Retrieved: 2026-12-05.
License: PostgreSQL License (https://www.postgresql.org/about/licence/). Documentation is distributed under the same
permissive license as PostgreSQL. See `data/LICENSE-POSTGRESQL.txt`.

Selection: breadth-first crawl of `https://www.postgresql.org/docs/16/`, following
documentation links inside the page content, skipping navigation/index pages and pages
with less than 1,000 characters of extractable text. HTML is stored verbatim; text is
extracted at ingestion time. Character offsets in chunks and gold spans index the
extracted text, not the HTML bytes.

| # | Title | Source | File | Retrieved | License |
|---|-------|--------|------|-----------|---------|
| 1 | PostgreSQL 16.16 Documentation | https://www.postgresql.org/docs/16/index.html | `16/index.html` | 2026-12-05 | PostgreSQL License |
| 2 | Preface | https://www.postgresql.org/docs/16/preface.html | `16/preface.html` | 2026-12-05 | PostgreSQL License |
| 3 | 1. What Is PostgreSQL? | https://www.postgresql.org/docs/16/intro-whatis.html | `16/intro-whatis.html` | 2026-12-05 | PostgreSQL License |
| 4 | 2. A Brief History of PostgreSQL | https://www.postgresql.org/docs/16/history.html | `16/history.html` | 2026-12-05 | PostgreSQL License |
| 5 | 4. Further Information | https://www.postgresql.org/docs/16/resources.html | `16/resources.html` | 2026-12-05 | PostgreSQL License |
| 6 | 5. Bug Reporting Guidelines | https://www.postgresql.org/docs/16/bug-reporting.html | `16/bug-reporting.html` | 2026-12-05 | PostgreSQL License |
| 7 | Part I. Tutorial | https://www.postgresql.org/docs/16/tutorial.html | `16/tutorial.html` | 2026-12-05 | PostgreSQL License |
| 8 | Part II. The SQL Language | https://www.postgresql.org/docs/16/sql.html | `16/sql.html` | 2026-12-05 | PostgreSQL License |
| 9 | Chapter 4. SQL Syntax | https://www.postgresql.org/docs/16/sql-syntax.html | `16/sql-syntax.html` | 2026-12-05 | PostgreSQL License |
| 10 | Chapter 5. Data Definition | https://www.postgresql.org/docs/16/ddl.html | `16/ddl.html` | 2026-12-05 | PostgreSQL License |
| 11 | Chapter 8. Data Types | https://www.postgresql.org/docs/16/datatype.html | `16/datatype.html` | 2026-12-05 | PostgreSQL License |
| 12 | Chapter 9. Functions and Operators | https://www.postgresql.org/docs/16/functions.html | `16/functions.html` | 2026-12-05 | PostgreSQL License |
| 13 | Chapter 10. Type Conversion | https://www.postgresql.org/docs/16/typeconv.html | `16/typeconv.html` | 2026-12-05 | PostgreSQL License |
| 14 | Chapter 12. Full Text Search | https://www.postgresql.org/docs/16/textsearch.html | `16/textsearch.html` | 2026-12-05 | PostgreSQL License |
| 15 | Chapter 13. Concurrency Control | https://www.postgresql.org/docs/16/mvcc.html | `16/mvcc.html` | 2026-12-05 | PostgreSQL License |
| 16 | Chapter 14. Performance Tips | https://www.postgresql.org/docs/16/performance-tips.html | `16/performance-tips.html` | 2026-12-05 | PostgreSQL License |
| 17 | Chapter 15. Parallel Query | https://www.postgresql.org/docs/16/parallel-query.html | `16/parallel-query.html` | 2026-12-05 | PostgreSQL License |
| 18 | Part III. Server Administration | https://www.postgresql.org/docs/16/admin.html | `16/admin.html` | 2026-12-05 | PostgreSQL License |
| 19 | Chapter 17. Installation from Source Code | https://www.postgresql.org/docs/16/installation.html | `16/installation.html` | 2026-12-05 | PostgreSQL License |
| 20 | Chapter 18. Installation from Source Code on Windows | https://www.postgresql.org/docs/16/install-windows.html | `16/install-windows.html` | 2026-12-05 | PostgreSQL License |
| 21 | Chapter 19. Server Setup and Operation | https://www.postgresql.org/docs/16/runtime.html | `16/runtime.html` | 2026-12-05 | PostgreSQL License |
| 22 | Chapter 20. Server Configuration | https://www.postgresql.org/docs/16/runtime-config.html | `16/runtime-config.html` | 2026-12-05 | PostgreSQL License |
| 23 | Chapter 21. Client Authentication | https://www.postgresql.org/docs/16/client-authentication.html | `16/client-authentication.html` | 2026-12-05 | PostgreSQL License |
| 24 | Chapter 22. Database Roles | https://www.postgresql.org/docs/16/user-manag.html | `16/user-manag.html` | 2026-12-05 | PostgreSQL License |
| 25 | Chapter 24. Localization | https://www.postgresql.org/docs/16/charset.html | `16/charset.html` | 2026-12-05 | PostgreSQL License |
| 26 | Chapter 25. Routine Database Maintenance Tasks | https://www.postgresql.org/docs/16/maintenance.html | `16/maintenance.html` | 2026-12-05 | PostgreSQL License |
| 27 | Chapter 26. Backup and Restore | https://www.postgresql.org/docs/16/backup.html | `16/backup.html` | 2026-12-05 | PostgreSQL License |
| 28 | Chapter 27. High Availability, Load Balancing, and Replication | https://www.postgresql.org/docs/16/high-availability.html | `16/high-availability.html` | 2026-12-05 | PostgreSQL License |
| 29 | Chapter 28. Monitoring Database Activity | https://www.postgresql.org/docs/16/monitoring.html | `16/monitoring.html` | 2026-12-05 | PostgreSQL License |
| 30 | Chapter 31. Logical Replication | https://www.postgresql.org/docs/16/logical-replication.html | `16/logical-replication.html` | 2026-12-05 | PostgreSQL License |
| 31 | Chapter 33. Regression Tests | https://www.postgresql.org/docs/16/regress.html | `16/regress.html` | 2026-12-05 | PostgreSQL License |
| 32 | Part IV. Client Interfaces | https://www.postgresql.org/docs/16/client-interfaces.html | `16/client-interfaces.html` | 2026-12-05 | PostgreSQL License |
| 33 | Chapter 34. libpq — C Library | https://www.postgresql.org/docs/16/libpq.html | `16/libpq.html` | 2026-12-05 | PostgreSQL License |
| 34 | Chapter 35. Large Objects | https://www.postgresql.org/docs/16/largeobjects.html | `16/largeobjects.html` | 2026-12-05 | PostgreSQL License |
| 35 | Chapter 36. ECPG — Embedded SQL in C | https://www.postgresql.org/docs/16/ecpg.html | `16/ecpg.html` | 2026-12-05 | PostgreSQL License |
| 36 | Chapter 37. The Information Schema | https://www.postgresql.org/docs/16/information-schema.html | `16/information-schema.html` | 2026-12-05 | PostgreSQL License |
| 37 | Part V. Server Programming | https://www.postgresql.org/docs/16/server-programming.html | `16/server-programming.html` | 2026-12-05 | PostgreSQL License |
| 38 | Chapter 38. Extending SQL | https://www.postgresql.org/docs/16/extend.html | `16/extend.html` | 2026-12-05 | PostgreSQL License |
| 39 | Chapter 39. Triggers | https://www.postgresql.org/docs/16/triggers.html | `16/triggers.html` | 2026-12-05 | PostgreSQL License |
| 40 | Chapter 41. The Rule System | https://www.postgresql.org/docs/16/rules.html | `16/rules.html` | 2026-12-05 | PostgreSQL License |
| 41 | Chapter 42. Procedural Languages | https://www.postgresql.org/docs/16/xplang.html | `16/xplang.html` | 2026-12-05 | PostgreSQL License |
| 42 | Chapter 43. PL/pgSQL — SQL Procedural Language | https://www.postgresql.org/docs/16/plpgsql.html | `16/plpgsql.html` | 2026-12-05 | PostgreSQL License |
| 43 | Chapter 45. PL/Perl — Perl Procedural Language | https://www.postgresql.org/docs/16/plperl.html | `16/plperl.html` | 2026-12-05 | PostgreSQL License |
| 44 | Chapter 46. PL/Python — Python Procedural Language | https://www.postgresql.org/docs/16/plpython.html | `16/plpython.html` | 2026-12-05 | PostgreSQL License |
| 45 | Chapter 47. Server Programming Interface | https://www.postgresql.org/docs/16/spi.html | `16/spi.html` | 2026-12-05 | PostgreSQL License |
| 46 | Chapter 48. Background Worker Processes | https://www.postgresql.org/docs/16/bgworker.html | `16/bgworker.html` | 2026-12-05 | PostgreSQL License |
| 47 | Chapter 49. Logical Decoding | https://www.postgresql.org/docs/16/logicaldecoding.html | `16/logicaldecoding.html` | 2026-12-05 | PostgreSQL License |
| 48 | Chapter 50. Replication Progress Tracking | https://www.postgresql.org/docs/16/replication-origins.html | `16/replication-origins.html` | 2026-12-05 | PostgreSQL License |
| 49 | Chapter 51. Archive Modules | https://www.postgresql.org/docs/16/archive-modules.html | `16/archive-modules.html` | 2026-12-05 | PostgreSQL License |
| 50 | Part VI. Reference | https://www.postgresql.org/docs/16/reference.html | `16/reference.html` | 2026-12-05 | PostgreSQL License |
| 51 | SQL Commands | https://www.postgresql.org/docs/16/sql-commands.html | `16/sql-commands.html` | 2026-12-05 | PostgreSQL License |
| 52 | PostgreSQL Client Applications | https://www.postgresql.org/docs/16/reference-client.html | `16/reference-client.html` | 2026-12-05 | PostgreSQL License |
| 53 | PostgreSQL Server Applications | https://www.postgresql.org/docs/16/reference-server.html | `16/reference-server.html` | 2026-12-05 | PostgreSQL License |
| 54 | Part VII. Internals | https://www.postgresql.org/docs/16/internals.html | `16/internals.html` | 2026-12-05 | PostgreSQL License |
| 55 | Chapter 52. Overview of PostgreSQL Internals | https://www.postgresql.org/docs/16/overview.html | `16/overview.html` | 2026-12-05 | PostgreSQL License |
| 56 | Chapter 53. System Catalogs | https://www.postgresql.org/docs/16/catalogs.html | `16/catalogs.html` | 2026-12-05 | PostgreSQL License |
| 57 | Chapter 54. System Views | https://www.postgresql.org/docs/16/views.html | `16/views.html` | 2026-12-05 | PostgreSQL License |
| 58 | Chapter 55. Frontend/Backend Protocol | https://www.postgresql.org/docs/16/protocol.html | `16/protocol.html` | 2026-12-05 | PostgreSQL License |
| 59 | Chapter 58. Writing a Procedural Language Handler | https://www.postgresql.org/docs/16/plhandler.html | `16/plhandler.html` | 2026-12-05 | PostgreSQL License |
| 60 | Chapter 59. Writing a Foreign Data Wrapper | https://www.postgresql.org/docs/16/fdwhandler.html | `16/fdwhandler.html` | 2026-12-05 | PostgreSQL License |
| 61 | Chapter 60. Writing a Table Sampling Method | https://www.postgresql.org/docs/16/tablesample-method.html | `16/tablesample-method.html` | 2026-12-05 | PostgreSQL License |
| 62 | Chapter 61. Writing a Custom Scan Provider | https://www.postgresql.org/docs/16/custom-scan.html | `16/custom-scan.html` | 2026-12-05 | PostgreSQL License |
| 63 | Chapter 63. Table Access Method Interface Definition | https://www.postgresql.org/docs/16/tableam.html | `16/tableam.html` | 2026-12-05 | PostgreSQL License |
| 64 | Chapter 64. Index Access Method Interface Definition | https://www.postgresql.org/docs/16/indexam.html | `16/indexam.html` | 2026-12-05 | PostgreSQL License |
| 65 | Chapter 65. Generic WAL Records | https://www.postgresql.org/docs/16/generic-wal.html | `16/generic-wal.html` | 2026-12-05 | PostgreSQL License |
| 66 | Chapter 66. Custom WAL Resource Managers | https://www.postgresql.org/docs/16/custom-rmgr.html | `16/custom-rmgr.html` | 2026-12-05 | PostgreSQL License |
| 67 | Chapter 75. System Catalog Declarations and Initial Contents | https://www.postgresql.org/docs/16/bki.html | `16/bki.html` | 2026-12-05 | PostgreSQL License |
| 68 | Chapter 77. Backup Manifest Format | https://www.postgresql.org/docs/16/backup-manifest-format.html | `16/backup-manifest-format.html` | 2026-12-05 | PostgreSQL License |
| 69 | Part VIII. Appendixes | https://www.postgresql.org/docs/16/appendixes.html | `16/appendixes.html` | 2026-12-05 | PostgreSQL License |
| 70 | Appendix A. PostgreSQL Error Codes | https://www.postgresql.org/docs/16/errcodes-appendix.html | `16/errcodes-appendix.html` | 2026-12-05 | PostgreSQL License |
| 71 | Appendix B. Date/Time Support | https://www.postgresql.org/docs/16/datetime-appendix.html | `16/datetime-appendix.html` | 2026-12-05 | PostgreSQL License |
| 72 | Appendix C. SQL Key Words | https://www.postgresql.org/docs/16/sql-keywords-appendix.html | `16/sql-keywords-appendix.html` | 2026-12-05 | PostgreSQL License |
| 73 | Appendix D. SQL Conformance | https://www.postgresql.org/docs/16/features.html | `16/features.html` | 2026-12-05 | PostgreSQL License |
| 74 | Appendix E. Release Notes | https://www.postgresql.org/docs/16/release.html | `16/release.html` | 2026-12-05 | PostgreSQL License |
| 75 | Appendix F. Additional Supplied Modules and Extensions | https://www.postgresql.org/docs/16/contrib.html | `16/contrib.html` | 2026-12-05 | PostgreSQL License |
| 76 | Appendix J. Documentation | https://www.postgresql.org/docs/16/docguide.html | `16/docguide.html` | 2026-12-05 | PostgreSQL License |
| 77 | Appendix K. PostgreSQL Limits | https://www.postgresql.org/docs/16/limits.html | `16/limits.html` | 2026-12-05 | PostgreSQL License |
| 78 | Appendix L. Acronyms | https://www.postgresql.org/docs/16/acronyms.html | `16/acronyms.html` | 2026-12-05 | PostgreSQL License |
| 79 | Appendix M. Glossary | https://www.postgresql.org/docs/16/glossary.html | `16/glossary.html` | 2026-12-05 | PostgreSQL License |
| 80 | Bibliography | https://www.postgresql.org/docs/16/biblio.html | `16/biblio.html` | 2026-12-05 | PostgreSQL License |
| 81 | 1.1. Installation | https://www.postgresql.org/docs/16/tutorial-install.html | `16/tutorial-install.html` | 2026-12-05 | PostgreSQL License |
| 82 | 1.2. Architectural Fundamentals | https://www.postgresql.org/docs/16/tutorial-arch.html | `16/tutorial-arch.html` | 2026-12-05 | PostgreSQL License |
| 83 | 1.3. Creating a Database | https://www.postgresql.org/docs/16/tutorial-createdb.html | `16/tutorial-createdb.html` | 2026-12-05 | PostgreSQL License |
| 84 | 1.4. Accessing a Database | https://www.postgresql.org/docs/16/tutorial-accessdb.html | `16/tutorial-accessdb.html` | 2026-12-05 | PostgreSQL License |
| 85 | 2.1. Introduction | https://www.postgresql.org/docs/16/tutorial-sql-intro.html | `16/tutorial-sql-intro.html` | 2026-12-05 | PostgreSQL License |
| 86 | 2.2. Concepts | https://www.postgresql.org/docs/16/tutorial-concepts.html | `16/tutorial-concepts.html` | 2026-12-05 | PostgreSQL License |
| 87 | 2.3. Creating a New Table | https://www.postgresql.org/docs/16/tutorial-table.html | `16/tutorial-table.html` | 2026-12-05 | PostgreSQL License |
| 88 | 2.4. Populating a Table With Rows | https://www.postgresql.org/docs/16/tutorial-populate.html | `16/tutorial-populate.html` | 2026-12-05 | PostgreSQL License |
| 89 | 2.5. Querying a Table | https://www.postgresql.org/docs/16/tutorial-select.html | `16/tutorial-select.html` | 2026-12-05 | PostgreSQL License |
| 90 | 2.6. Joins Between Tables | https://www.postgresql.org/docs/16/tutorial-join.html | `16/tutorial-join.html` | 2026-12-05 | PostgreSQL License |
| 91 | 2.7. Aggregate Functions | https://www.postgresql.org/docs/16/tutorial-agg.html | `16/tutorial-agg.html` | 2026-12-05 | PostgreSQL License |
| 92 | 3.3. Foreign Keys | https://www.postgresql.org/docs/16/tutorial-fk.html | `16/tutorial-fk.html` | 2026-12-05 | PostgreSQL License |
| 93 | 3.4. Transactions | https://www.postgresql.org/docs/16/tutorial-transactions.html | `16/tutorial-transactions.html` | 2026-12-05 | PostgreSQL License |
| 94 | 3.5. Window Functions | https://www.postgresql.org/docs/16/tutorial-window.html | `16/tutorial-window.html` | 2026-12-05 | PostgreSQL License |
| 95 | 3.6. Inheritance | https://www.postgresql.org/docs/16/tutorial-inheritance.html | `16/tutorial-inheritance.html` | 2026-12-05 | PostgreSQL License |
| 96 | 4.1. Lexical Structure | https://www.postgresql.org/docs/16/sql-syntax-lexical.html | `16/sql-syntax-lexical.html` | 2026-12-05 | PostgreSQL License |
| 97 | 4.2. Value Expressions | https://www.postgresql.org/docs/16/sql-expressions.html | `16/sql-expressions.html` | 2026-12-05 | PostgreSQL License |
| 98 | 4.3. Calling Functions | https://www.postgresql.org/docs/16/sql-syntax-calling-funcs.html | `16/sql-syntax-calling-funcs.html` | 2026-12-05 | PostgreSQL License |
| 99 | 5.1. Table Basics | https://www.postgresql.org/docs/16/ddl-basics.html | `16/ddl-basics.html` | 2026-12-05 | PostgreSQL License |
| 100 | 5.2. Default Values | https://www.postgresql.org/docs/16/ddl-default.html | `16/ddl-default.html` | 2026-12-05 | PostgreSQL License |
| 101 | 5.3. Generated Columns | https://www.postgresql.org/docs/16/ddl-generated-columns.html | `16/ddl-generated-columns.html` | 2026-12-05 | PostgreSQL License |
| 102 | 5.4. Constraints | https://www.postgresql.org/docs/16/ddl-constraints.html | `16/ddl-constraints.html` | 2026-12-05 | PostgreSQL License |
| 103 | 5.5. System Columns | https://www.postgresql.org/docs/16/ddl-system-columns.html | `16/ddl-system-columns.html` | 2026-12-05 | PostgreSQL License |
| 104 | 5.6. Modifying Tables | https://www.postgresql.org/docs/16/ddl-alter.html | `16/ddl-alter.html` | 2026-12-05 | PostgreSQL License |
| 105 | 5.7. Privileges | https://www.postgresql.org/docs/16/ddl-priv.html | `16/ddl-priv.html` | 2026-12-05 | PostgreSQL License |
| 106 | 5.8. Row Security Policies | https://www.postgresql.org/docs/16/ddl-rowsecurity.html | `16/ddl-rowsecurity.html` | 2026-12-05 | PostgreSQL License |
| 107 | 5.9. Schemas | https://www.postgresql.org/docs/16/ddl-schemas.html | `16/ddl-schemas.html` | 2026-12-05 | PostgreSQL License |
| 108 | 5.10. Inheritance | https://www.postgresql.org/docs/16/ddl-inherit.html | `16/ddl-inherit.html` | 2026-12-05 | PostgreSQL License |
| 109 | 5.11. Table Partitioning | https://www.postgresql.org/docs/16/ddl-partitioning.html | `16/ddl-partitioning.html` | 2026-12-05 | PostgreSQL License |
| 110 | 5.12. Foreign Data | https://www.postgresql.org/docs/16/ddl-foreign-data.html | `16/ddl-foreign-data.html` | 2026-12-05 | PostgreSQL License |
| 111 | 5.14. Dependency Tracking | https://www.postgresql.org/docs/16/ddl-depend.html | `16/ddl-depend.html` | 2026-12-05 | PostgreSQL License |
| 112 | 6.1. Inserting Data | https://www.postgresql.org/docs/16/dml-insert.html | `16/dml-insert.html` | 2026-12-05 | PostgreSQL License |
| 113 | 6.2. Updating Data | https://www.postgresql.org/docs/16/dml-update.html | `16/dml-update.html` | 2026-12-05 | PostgreSQL License |
| 114 | 6.3. Deleting Data | https://www.postgresql.org/docs/16/dml-delete.html | `16/dml-delete.html` | 2026-12-05 | PostgreSQL License |
| 115 | 6.4. Returning Data from Modified Rows | https://www.postgresql.org/docs/16/dml-returning.html | `16/dml-returning.html` | 2026-12-05 | PostgreSQL License |
| 116 | 7.1. Overview | https://www.postgresql.org/docs/16/queries-overview.html | `16/queries-overview.html` | 2026-12-05 | PostgreSQL License |
| 117 | 7.2. Table Expressions | https://www.postgresql.org/docs/16/queries-table-expressions.html | `16/queries-table-expressions.html` | 2026-12-05 | PostgreSQL License |
| 118 | 7.3. Select Lists | https://www.postgresql.org/docs/16/queries-select-lists.html | `16/queries-select-lists.html` | 2026-12-05 | PostgreSQL License |
| 119 | 7.4. Combining Queries (UNION, INTERSECT, EXCEPT) | https://www.postgresql.org/docs/16/queries-union.html | `16/queries-union.html` | 2026-12-05 | PostgreSQL License |
| 120 | 7.5. Sorting Rows (ORDER BY) | https://www.postgresql.org/docs/16/queries-order.html | `16/queries-order.html` | 2026-12-05 | PostgreSQL License |
| 121 | 7.6. LIMIT and OFFSET | https://www.postgresql.org/docs/16/queries-limit.html | `16/queries-limit.html` | 2026-12-05 | PostgreSQL License |
| 122 | 7.7. VALUES Lists | https://www.postgresql.org/docs/16/queries-values.html | `16/queries-values.html` | 2026-12-05 | PostgreSQL License |
| 123 | 7.8. WITH Queries (Common Table Expressions) | https://www.postgresql.org/docs/16/queries-with.html | `16/queries-with.html` | 2026-12-05 | PostgreSQL License |
| 124 | 8.1. Numeric Types | https://www.postgresql.org/docs/16/datatype-numeric.html | `16/datatype-numeric.html` | 2026-12-05 | PostgreSQL License |
| 125 | 8.2. Monetary Types | https://www.postgresql.org/docs/16/datatype-money.html | `16/datatype-money.html` | 2026-12-05 | PostgreSQL License |
| 126 | 8.3. Character Types | https://www.postgresql.org/docs/16/datatype-character.html | `16/datatype-character.html` | 2026-12-05 | PostgreSQL License |
| 127 | 8.4. Binary Data Types | https://www.postgresql.org/docs/16/datatype-binary.html | `16/datatype-binary.html` | 2026-12-05 | PostgreSQL License |
| 128 | 8.5. Date/Time Types | https://www.postgresql.org/docs/16/datatype-datetime.html | `16/datatype-datetime.html` | 2026-12-05 | PostgreSQL License |
| 129 | 8.6. Boolean Type | https://www.postgresql.org/docs/16/datatype-boolean.html | `16/datatype-boolean.html` | 2026-12-05 | PostgreSQL License |
| 130 | 8.7. Enumerated Types | https://www.postgresql.org/docs/16/datatype-enum.html | `16/datatype-enum.html` | 2026-12-05 | PostgreSQL License |
| 131 | 8.8. Geometric Types | https://www.postgresql.org/docs/16/datatype-geometric.html | `16/datatype-geometric.html` | 2026-12-05 | PostgreSQL License |
| 132 | 8.9. Network Address Types | https://www.postgresql.org/docs/16/datatype-net-types.html | `16/datatype-net-types.html` | 2026-12-05 | PostgreSQL License |
| 133 | 8.10. Bit String Types | https://www.postgresql.org/docs/16/datatype-bit.html | `16/datatype-bit.html` | 2026-12-05 | PostgreSQL License |
| 134 | 8.11. Text Search Types | https://www.postgresql.org/docs/16/datatype-textsearch.html | `16/datatype-textsearch.html` | 2026-12-05 | PostgreSQL License |
| 135 | 8.12. UUID Type | https://www.postgresql.org/docs/16/datatype-uuid.html | `16/datatype-uuid.html` | 2026-12-05 | PostgreSQL License |
| 136 | 8.13. XML Type | https://www.postgresql.org/docs/16/datatype-xml.html | `16/datatype-xml.html` | 2026-12-05 | PostgreSQL License |
| 137 | 8.14. JSON Types | https://www.postgresql.org/docs/16/datatype-json.html | `16/datatype-json.html` | 2026-12-05 | PostgreSQL License |
| 138 | 8.15. Arrays | https://www.postgresql.org/docs/16/arrays.html | `16/arrays.html` | 2026-12-05 | PostgreSQL License |
| 139 | 8.16. Composite Types | https://www.postgresql.org/docs/16/rowtypes.html | `16/rowtypes.html` | 2026-12-05 | PostgreSQL License |
| 140 | 8.17. Range Types | https://www.postgresql.org/docs/16/rangetypes.html | `16/rangetypes.html` | 2026-12-05 | PostgreSQL License |
| 141 | 8.18. Domain Types | https://www.postgresql.org/docs/16/domains.html | `16/domains.html` | 2026-12-05 | PostgreSQL License |
| 142 | 8.19. Object Identifier Types | https://www.postgresql.org/docs/16/datatype-oid.html | `16/datatype-oid.html` | 2026-12-05 | PostgreSQL License |
| 143 | 8.20. pg_lsn Type | https://www.postgresql.org/docs/16/datatype-pg-lsn.html | `16/datatype-pg-lsn.html` | 2026-12-05 | PostgreSQL License |
| 144 | 8.21. Pseudo-Types | https://www.postgresql.org/docs/16/datatype-pseudo.html | `16/datatype-pseudo.html` | 2026-12-05 | PostgreSQL License |
| 145 | 9.1. Logical Operators | https://www.postgresql.org/docs/16/functions-logical.html | `16/functions-logical.html` | 2026-12-05 | PostgreSQL License |
| 146 | 9.2. Comparison Functions and Operators | https://www.postgresql.org/docs/16/functions-comparison.html | `16/functions-comparison.html` | 2026-12-05 | PostgreSQL License |
| 147 | 9.3. Mathematical Functions and Operators | https://www.postgresql.org/docs/16/functions-math.html | `16/functions-math.html` | 2026-12-05 | PostgreSQL License |
| 148 | 9.4. String Functions and Operators | https://www.postgresql.org/docs/16/functions-string.html | `16/functions-string.html` | 2026-12-05 | PostgreSQL License |
| 149 | 9.5. Binary String Functions and Operators | https://www.postgresql.org/docs/16/functions-binarystring.html | `16/functions-binarystring.html` | 2026-12-05 | PostgreSQL License |
| 150 | 9.6. Bit String Functions and Operators | https://www.postgresql.org/docs/16/functions-bitstring.html | `16/functions-bitstring.html` | 2026-12-05 | PostgreSQL License |
| 151 | 9.7. Pattern Matching | https://www.postgresql.org/docs/16/functions-matching.html | `16/functions-matching.html` | 2026-12-05 | PostgreSQL License |
| 152 | 9.8. Data Type Formatting Functions | https://www.postgresql.org/docs/16/functions-formatting.html | `16/functions-formatting.html` | 2026-12-05 | PostgreSQL License |
| 153 | 9.9. Date/Time Functions and Operators | https://www.postgresql.org/docs/16/functions-datetime.html | `16/functions-datetime.html` | 2026-12-05 | PostgreSQL License |
| 154 | 9.10. Enum Support Functions | https://www.postgresql.org/docs/16/functions-enum.html | `16/functions-enum.html` | 2026-12-05 | PostgreSQL License |
| 155 | 9.11. Geometric Functions and Operators | https://www.postgresql.org/docs/16/functions-geometry.html | `16/functions-geometry.html` | 2026-12-05 | PostgreSQL License |
| 156 | 9.12. Network Address Functions and Operators | https://www.postgresql.org/docs/16/functions-net.html | `16/functions-net.html` | 2026-12-05 | PostgreSQL License |
| 157 | 9.13. Text Search Functions and Operators | https://www.postgresql.org/docs/16/functions-textsearch.html | `16/functions-textsearch.html` | 2026-12-05 | PostgreSQL License |
| 158 | 9.15. XML Functions | https://www.postgresql.org/docs/16/functions-xml.html | `16/functions-xml.html` | 2026-12-05 | PostgreSQL License |
| 159 | 9.16. JSON Functions and Operators | https://www.postgresql.org/docs/16/functions-json.html | `16/functions-json.html` | 2026-12-05 | PostgreSQL License |
| 160 | 9.17. Sequence Manipulation Functions | https://www.postgresql.org/docs/16/functions-sequence.html | `16/functions-sequence.html` | 2026-12-05 | PostgreSQL License |
| 161 | 9.18. Conditional Expressions | https://www.postgresql.org/docs/16/functions-conditional.html | `16/functions-conditional.html` | 2026-12-05 | PostgreSQL License |
| 162 | 9.19. Array Functions and Operators | https://www.postgresql.org/docs/16/functions-array.html | `16/functions-array.html` | 2026-12-05 | PostgreSQL License |
| 163 | 9.20. Range/Multirange Functions and Operators | https://www.postgresql.org/docs/16/functions-range.html | `16/functions-range.html` | 2026-12-05 | PostgreSQL License |
| 164 | 9.21. Aggregate Functions | https://www.postgresql.org/docs/16/functions-aggregate.html | `16/functions-aggregate.html` | 2026-12-05 | PostgreSQL License |
| 165 | 9.22. Window Functions | https://www.postgresql.org/docs/16/functions-window.html | `16/functions-window.html` | 2026-12-05 | PostgreSQL License |
| 166 | 9.23. Subquery Expressions | https://www.postgresql.org/docs/16/functions-subquery.html | `16/functions-subquery.html` | 2026-12-05 | PostgreSQL License |
| 167 | 9.24. Row and Array Comparisons | https://www.postgresql.org/docs/16/functions-comparisons.html | `16/functions-comparisons.html` | 2026-12-05 | PostgreSQL License |
| 168 | 9.25. Set Returning Functions | https://www.postgresql.org/docs/16/functions-srf.html | `16/functions-srf.html` | 2026-12-05 | PostgreSQL License |
| 169 | 9.26. System Information Functions and Operators | https://www.postgresql.org/docs/16/functions-info.html | `16/functions-info.html` | 2026-12-05 | PostgreSQL License |
| 170 | 9.27. System Administration Functions | https://www.postgresql.org/docs/16/functions-admin.html | `16/functions-admin.html` | 2026-12-05 | PostgreSQL License |
| 171 | 9.28. Trigger Functions | https://www.postgresql.org/docs/16/functions-trigger.html | `16/functions-trigger.html` | 2026-12-05 | PostgreSQL License |
| 172 | 9.29. Event Trigger Functions | https://www.postgresql.org/docs/16/functions-event-triggers.html | `16/functions-event-triggers.html` | 2026-12-05 | PostgreSQL License |
| 173 | 9.30. Statistics Information Functions | https://www.postgresql.org/docs/16/functions-statistics.html | `16/functions-statistics.html` | 2026-12-05 | PostgreSQL License |
| 174 | 10.1. Overview | https://www.postgresql.org/docs/16/typeconv-overview.html | `16/typeconv-overview.html` | 2026-12-05 | PostgreSQL License |
| 175 | 10.2. Operators | https://www.postgresql.org/docs/16/typeconv-oper.html | `16/typeconv-oper.html` | 2026-12-05 | PostgreSQL License |
| 176 | 10.3. Functions | https://www.postgresql.org/docs/16/typeconv-func.html | `16/typeconv-func.html` | 2026-12-05 | PostgreSQL License |
| 177 | 10.4. Value Storage | https://www.postgresql.org/docs/16/typeconv-query.html | `16/typeconv-query.html` | 2026-12-05 | PostgreSQL License |
| 178 | 10.5. UNION, CASE, and Related Constructs | https://www.postgresql.org/docs/16/typeconv-union-case.html | `16/typeconv-union-case.html` | 2026-12-05 | PostgreSQL License |
| 179 | 10.6. SELECT Output Columns | https://www.postgresql.org/docs/16/typeconv-select.html | `16/typeconv-select.html` | 2026-12-05 | PostgreSQL License |
| 180 | 11.1. Introduction | https://www.postgresql.org/docs/16/indexes-intro.html | `16/indexes-intro.html` | 2026-12-05 | PostgreSQL License |
| 181 | 11.2. Index Types | https://www.postgresql.org/docs/16/indexes-types.html | `16/indexes-types.html` | 2026-12-05 | PostgreSQL License |
| 182 | 11.3. Multicolumn Indexes | https://www.postgresql.org/docs/16/indexes-multicolumn.html | `16/indexes-multicolumn.html` | 2026-12-05 | PostgreSQL License |
| 183 | 11.4. Indexes and ORDER BY | https://www.postgresql.org/docs/16/indexes-ordering.html | `16/indexes-ordering.html` | 2026-12-05 | PostgreSQL License |
| 184 | 11.5. Combining Multiple Indexes | https://www.postgresql.org/docs/16/indexes-bitmap-scans.html | `16/indexes-bitmap-scans.html` | 2026-12-05 | PostgreSQL License |
| 185 | 11.6. Unique Indexes | https://www.postgresql.org/docs/16/indexes-unique.html | `16/indexes-unique.html` | 2026-12-05 | PostgreSQL License |
| 186 | 11.7. Indexes on Expressions | https://www.postgresql.org/docs/16/indexes-expressional.html | `16/indexes-expressional.html` | 2026-12-05 | PostgreSQL License |
| 187 | 11.8. Partial Indexes | https://www.postgresql.org/docs/16/indexes-partial.html | `16/indexes-partial.html` | 2026-12-05 | PostgreSQL License |
| 188 | 11.9. Index-Only Scans and Covering Indexes | https://www.postgresql.org/docs/16/indexes-index-only-scans.html | `16/indexes-index-only-scans.html` | 2026-12-05 | PostgreSQL License |
| 189 | 11.10. Operator Classes and Operator Families | https://www.postgresql.org/docs/16/indexes-opclass.html | `16/indexes-opclass.html` | 2026-12-05 | PostgreSQL License |
| 190 | 11.11. Indexes and Collations | https://www.postgresql.org/docs/16/indexes-collations.html | `16/indexes-collations.html` | 2026-12-05 | PostgreSQL License |
| 191 | 11.12. Examining Index Usage | https://www.postgresql.org/docs/16/indexes-examine.html | `16/indexes-examine.html` | 2026-12-05 | PostgreSQL License |
| 192 | 12.1. Introduction | https://www.postgresql.org/docs/16/textsearch-intro.html | `16/textsearch-intro.html` | 2026-12-05 | PostgreSQL License |
| 193 | 12.2. Tables and Indexes | https://www.postgresql.org/docs/16/textsearch-tables.html | `16/textsearch-tables.html` | 2026-12-05 | PostgreSQL License |
| 194 | 12.3. Controlling Text Search | https://www.postgresql.org/docs/16/textsearch-controls.html | `16/textsearch-controls.html` | 2026-12-05 | PostgreSQL License |
| 195 | 12.4. Additional Features | https://www.postgresql.org/docs/16/textsearch-features.html | `16/textsearch-features.html` | 2026-12-05 | PostgreSQL License |
| 196 | 12.5. Parsers | https://www.postgresql.org/docs/16/textsearch-parsers.html | `16/textsearch-parsers.html` | 2026-12-05 | PostgreSQL License |
| 197 | 12.6. Dictionaries | https://www.postgresql.org/docs/16/textsearch-dictionaries.html | `16/textsearch-dictionaries.html` | 2026-12-05 | PostgreSQL License |
| 198 | 12.7. Configuration Example | https://www.postgresql.org/docs/16/textsearch-configuration.html | `16/textsearch-configuration.html` | 2026-12-05 | PostgreSQL License |
| 199 | 12.8. Testing and Debugging Text Search | https://www.postgresql.org/docs/16/textsearch-debugging.html | `16/textsearch-debugging.html` | 2026-12-05 | PostgreSQL License |
| 200 | 12.9. Preferred Index Types for Text Search | https://www.postgresql.org/docs/16/textsearch-indexes.html | `16/textsearch-indexes.html` | 2026-12-05 | PostgreSQL License |
| 201 | 12.10. psql Support | https://www.postgresql.org/docs/16/textsearch-psql.html | `16/textsearch-psql.html` | 2026-12-05 | PostgreSQL License |
| 202 | 13.1. Introduction | https://www.postgresql.org/docs/16/mvcc-intro.html | `16/mvcc-intro.html` | 2026-12-05 | PostgreSQL License |
| 203 | 13.2. Transaction Isolation | https://www.postgresql.org/docs/16/transaction-iso.html | `16/transaction-iso.html` | 2026-12-05 | PostgreSQL License |
| 204 | 13.3. Explicit Locking | https://www.postgresql.org/docs/16/explicit-locking.html | `16/explicit-locking.html` | 2026-12-05 | PostgreSQL License |
| 205 | 13.4. Data Consistency Checks at the Application Level | https://www.postgresql.org/docs/16/applevel-consistency.html | `16/applevel-consistency.html` | 2026-12-05 | PostgreSQL License |
| 206 | 13.5. Serialization Failure Handling | https://www.postgresql.org/docs/16/mvcc-serialization-failure-handling.html | `16/mvcc-serialization-failure-handling.html` | 2026-12-05 | PostgreSQL License |
| 207 | 13.6. Caveats | https://www.postgresql.org/docs/16/mvcc-caveats.html | `16/mvcc-caveats.html` | 2026-12-05 | PostgreSQL License |
| 208 | 13.7. Locking and Indexes | https://www.postgresql.org/docs/16/locking-indexes.html | `16/locking-indexes.html` | 2026-12-05 | PostgreSQL License |
| 209 | 14.1. Using EXPLAIN | https://www.postgresql.org/docs/16/using-explain.html | `16/using-explain.html` | 2026-12-05 | PostgreSQL License |
| 210 | 14.2. Statistics Used by the Planner | https://www.postgresql.org/docs/16/planner-stats.html | `16/planner-stats.html` | 2026-12-05 | PostgreSQL License |
| 211 | 14.3. Controlling the Planner with Explicit JOIN Clauses | https://www.postgresql.org/docs/16/explicit-joins.html | `16/explicit-joins.html` | 2026-12-05 | PostgreSQL License |
| 212 | 14.4. Populating a Database | https://www.postgresql.org/docs/16/populate.html | `16/populate.html` | 2026-12-05 | PostgreSQL License |
| 213 | 14.5. Non-Durable Settings | https://www.postgresql.org/docs/16/non-durability.html | `16/non-durability.html` | 2026-12-05 | PostgreSQL License |
| 214 | 15.1. How Parallel Query Works | https://www.postgresql.org/docs/16/how-parallel-query-works.html | `16/how-parallel-query-works.html` | 2026-12-05 | PostgreSQL License |
| 215 | 15.2. When Can Parallel Query Be Used? | https://www.postgresql.org/docs/16/when-can-parallel-query-be-used.html | `16/when-can-parallel-query-be-used.html` | 2026-12-05 | PostgreSQL License |
| 216 | 15.3. Parallel Plans | https://www.postgresql.org/docs/16/parallel-plans.html | `16/parallel-plans.html` | 2026-12-05 | PostgreSQL License |
| 217 | 15.4. Parallel Safety | https://www.postgresql.org/docs/16/parallel-safety.html | `16/parallel-safety.html` | 2026-12-05 | PostgreSQL License |
| 218 | CREATE TYPE | https://www.postgresql.org/docs/16/sql-createtype.html | `16/sql-createtype.html` | 2026-12-05 | PostgreSQL License |
| 219 | 17.1. Requirements | https://www.postgresql.org/docs/16/install-requirements.html | `16/install-requirements.html` | 2026-12-05 | PostgreSQL License |
| 220 | 17.3. Building and Installation with Autoconf and Make | https://www.postgresql.org/docs/16/install-make.html | `16/install-make.html` | 2026-12-05 | PostgreSQL License |
| 221 | 17.4. Building and Installation with Meson | https://www.postgresql.org/docs/16/install-meson.html | `16/install-meson.html` | 2026-12-05 | PostgreSQL License |
| 222 | 17.5. Post-Installation Setup | https://www.postgresql.org/docs/16/install-post.html | `16/install-post.html` | 2026-12-05 | PostgreSQL License |
| 223 | 17.6. Supported Platforms | https://www.postgresql.org/docs/16/supported-platforms.html | `16/supported-platforms.html` | 2026-12-05 | PostgreSQL License |
| 224 | 17.7. Platform-Specific Notes | https://www.postgresql.org/docs/16/installation-platform-notes.html | `16/installation-platform-notes.html` | 2026-12-05 | PostgreSQL License |
| 225 | 18.1. Building with Visual C++ or the Microsoft Windows SDK | https://www.postgresql.org/docs/16/install-windows-full.html | `16/install-windows-full.html` | 2026-12-05 | PostgreSQL License |
| 226 | 19.1. The PostgreSQL User Account | https://www.postgresql.org/docs/16/postgres-user.html | `16/postgres-user.html` | 2026-12-05 | PostgreSQL License |
| 227 | 19.2. Creating a Database Cluster | https://www.postgresql.org/docs/16/creating-cluster.html | `16/creating-cluster.html` | 2026-12-05 | PostgreSQL License |
| 228 | 19.3. Starting the Database Server | https://www.postgresql.org/docs/16/server-start.html | `16/server-start.html` | 2026-12-05 | PostgreSQL License |
| 229 | 19.4. Managing Kernel Resources | https://www.postgresql.org/docs/16/kernel-resources.html | `16/kernel-resources.html` | 2026-12-05 | PostgreSQL License |
| 230 | 19.5. Shutting Down the Server | https://www.postgresql.org/docs/16/server-shutdown.html | `16/server-shutdown.html` | 2026-12-05 | PostgreSQL License |
| 231 | 19.6. Upgrading a PostgreSQL Cluster | https://www.postgresql.org/docs/16/upgrading.html | `16/upgrading.html` | 2026-12-05 | PostgreSQL License |
| 232 | 19.7. Preventing Server Spoofing | https://www.postgresql.org/docs/16/preventing-server-spoofing.html | `16/preventing-server-spoofing.html` | 2026-12-05 | PostgreSQL License |
| 233 | 19.8. Encryption Options | https://www.postgresql.org/docs/16/encryption-options.html | `16/encryption-options.html` | 2026-12-05 | PostgreSQL License |
| 234 | 19.9. Secure TCP/IP Connections with SSL | https://www.postgresql.org/docs/16/ssl-tcp.html | `16/ssl-tcp.html` | 2026-12-05 | PostgreSQL License |
| 235 | 19.10. Secure TCP/IP Connections with GSSAPI Encryption | https://www.postgresql.org/docs/16/gssapi-enc.html | `16/gssapi-enc.html` | 2026-12-05 | PostgreSQL License |
| 236 | 19.11. Secure TCP/IP Connections with SSH Tunnels | https://www.postgresql.org/docs/16/ssh-tunnels.html | `16/ssh-tunnels.html` | 2026-12-05 | PostgreSQL License |
| 237 | 20.1. Setting Parameters | https://www.postgresql.org/docs/16/config-setting.html | `16/config-setting.html` | 2026-12-05 | PostgreSQL License |
| 238 | 20.2. File Locations | https://www.postgresql.org/docs/16/runtime-config-file-locations.html | `16/runtime-config-file-locations.html` | 2026-12-05 | PostgreSQL License |
| 239 | 20.3. Connections and Authentication | https://www.postgresql.org/docs/16/runtime-config-connection.html | `16/runtime-config-connection.html` | 2026-12-05 | PostgreSQL License |
| 240 | 20.4. Resource Consumption | https://www.postgresql.org/docs/16/runtime-config-resource.html | `16/runtime-config-resource.html` | 2026-12-05 | PostgreSQL License |
| 241 | 20.5. Write Ahead Log | https://www.postgresql.org/docs/16/runtime-config-wal.html | `16/runtime-config-wal.html` | 2026-12-05 | PostgreSQL License |
| 242 | 20.6. Replication | https://www.postgresql.org/docs/16/runtime-config-replication.html | `16/runtime-config-replication.html` | 2026-12-05 | PostgreSQL License |
| 243 | 20.7. Query Planning | https://www.postgresql.org/docs/16/runtime-config-query.html | `16/runtime-config-query.html` | 2026-12-05 | PostgreSQL License |
| 244 | 20.8. Error Reporting and Logging | https://www.postgresql.org/docs/16/runtime-config-logging.html | `16/runtime-config-logging.html` | 2026-12-05 | PostgreSQL License |
| 245 | 20.9. Run-time Statistics | https://www.postgresql.org/docs/16/runtime-config-statistics.html | `16/runtime-config-statistics.html` | 2026-12-05 | PostgreSQL License |
| 246 | 20.10. Automatic Vacuuming | https://www.postgresql.org/docs/16/runtime-config-autovacuum.html | `16/runtime-config-autovacuum.html` | 2026-12-05 | PostgreSQL License |
| 247 | 20.11. Client Connection Defaults | https://www.postgresql.org/docs/16/runtime-config-client.html | `16/runtime-config-client.html` | 2026-12-05 | PostgreSQL License |
| 248 | 20.12. Lock Management | https://www.postgresql.org/docs/16/runtime-config-locks.html | `16/runtime-config-locks.html` | 2026-12-05 | PostgreSQL License |
| 249 | 20.13. Version and Platform Compatibility | https://www.postgresql.org/docs/16/runtime-config-compatible.html | `16/runtime-config-compatible.html` | 2026-12-05 | PostgreSQL License |
| 250 | 20.14. Error Handling | https://www.postgresql.org/docs/16/runtime-config-error-handling.html | `16/runtime-config-error-handling.html` | 2026-12-05 | PostgreSQL License |
| 251 | 20.15. Preset Options | https://www.postgresql.org/docs/16/runtime-config-preset.html | `16/runtime-config-preset.html` | 2026-12-05 | PostgreSQL License |
| 252 | 20.16. Customized Options | https://www.postgresql.org/docs/16/runtime-config-custom.html | `16/runtime-config-custom.html` | 2026-12-05 | PostgreSQL License |
| 253 | 20.17. Developer Options | https://www.postgresql.org/docs/16/runtime-config-developer.html | `16/runtime-config-developer.html` | 2026-12-05 | PostgreSQL License |
| 254 | 20.18. Short Options | https://www.postgresql.org/docs/16/runtime-config-short.html | `16/runtime-config-short.html` | 2026-12-05 | PostgreSQL License |
| 255 | 21.1. The pg_hba.conf File | https://www.postgresql.org/docs/16/auth-pg-hba-conf.html | `16/auth-pg-hba-conf.html` | 2026-12-05 | PostgreSQL License |
| 256 | 21.2. User Name Maps | https://www.postgresql.org/docs/16/auth-username-maps.html | `16/auth-username-maps.html` | 2026-12-05 | PostgreSQL License |
| 257 | 21.3. Authentication Methods | https://www.postgresql.org/docs/16/auth-methods.html | `16/auth-methods.html` | 2026-12-05 | PostgreSQL License |
| 258 | 21.4. Trust Authentication | https://www.postgresql.org/docs/16/auth-trust.html | `16/auth-trust.html` | 2026-12-05 | PostgreSQL License |
| 259 | 21.5. Password Authentication | https://www.postgresql.org/docs/16/auth-password.html | `16/auth-password.html` | 2026-12-05 | PostgreSQL License |
| 260 | 21.6. GSSAPI Authentication | https://www.postgresql.org/docs/16/gssapi-auth.html | `16/gssapi-auth.html` | 2026-12-05 | PostgreSQL License |
| 261 | 21.7. SSPI Authentication | https://www.postgresql.org/docs/16/sspi-auth.html | `16/sspi-auth.html` | 2026-12-05 | PostgreSQL License |
| 262 | 21.8. Ident Authentication | https://www.postgresql.org/docs/16/auth-ident.html | `16/auth-ident.html` | 2026-12-05 | PostgreSQL License |
| 263 | 21.10. LDAP Authentication | https://www.postgresql.org/docs/16/auth-ldap.html | `16/auth-ldap.html` | 2026-12-05 | PostgreSQL License |
| 264 | 21.11. RADIUS Authentication | https://www.postgresql.org/docs/16/auth-radius.html | `16/auth-radius.html` | 2026-12-05 | PostgreSQL License |
| 265 | 21.12. Certificate Authentication | https://www.postgresql.org/docs/16/auth-cert.html | `16/auth-cert.html` | 2026-12-05 | PostgreSQL License |
| 266 | 21.13. PAM Authentication | https://www.postgresql.org/docs/16/auth-pam.html | `16/auth-pam.html` | 2026-12-05 | PostgreSQL License |
| 267 | 21.14. BSD Authentication | https://www.postgresql.org/docs/16/auth-bsd.html | `16/auth-bsd.html` | 2026-12-05 | PostgreSQL License |
| 268 | 21.15. Authentication Problems | https://www.postgresql.org/docs/16/client-authentication-problems.html | `16/client-authentication-problems.html` | 2026-12-05 | PostgreSQL License |
| 269 | 22.1. Database Roles | https://www.postgresql.org/docs/16/database-roles.html | `16/database-roles.html` | 2026-12-05 | PostgreSQL License |
| 270 | 22.2. Role Attributes | https://www.postgresql.org/docs/16/role-attributes.html | `16/role-attributes.html` | 2026-12-05 | PostgreSQL License |
| 271 | 22.3. Role Membership | https://www.postgresql.org/docs/16/role-membership.html | `16/role-membership.html` | 2026-12-05 | PostgreSQL License |
| 272 | 22.4. Dropping Roles | https://www.postgresql.org/docs/16/role-removal.html | `16/role-removal.html` | 2026-12-05 | PostgreSQL License |
| 273 | 22.5. Predefined Roles | https://www.postgresql.org/docs/16/predefined-roles.html | `16/predefined-roles.html` | 2026-12-05 | PostgreSQL License |
| 274 | 22.6. Function Security | https://www.postgresql.org/docs/16/perm-functions.html | `16/perm-functions.html` | 2026-12-05 | PostgreSQL License |
| 275 | 23.1. Overview | https://www.postgresql.org/docs/16/manage-ag-overview.html | `16/manage-ag-overview.html` | 2026-12-05 | PostgreSQL License |
| 276 | 23.2. Creating a Database | https://www.postgresql.org/docs/16/manage-ag-createdb.html | `16/manage-ag-createdb.html` | 2026-12-05 | PostgreSQL License |
| 277 | 23.3. Template Databases | https://www.postgresql.org/docs/16/manage-ag-templatedbs.html | `16/manage-ag-templatedbs.html` | 2026-12-05 | PostgreSQL License |
| 278 | 23.4. Database Configuration | https://www.postgresql.org/docs/16/manage-ag-config.html | `16/manage-ag-config.html` | 2026-12-05 | PostgreSQL License |
| 279 | 23.6. Tablespaces | https://www.postgresql.org/docs/16/manage-ag-tablespaces.html | `16/manage-ag-tablespaces.html` | 2026-12-05 | PostgreSQL License |
| 280 | 24.1. Locale Support | https://www.postgresql.org/docs/16/locale.html | `16/locale.html` | 2026-12-05 | PostgreSQL License |
| 281 | 24.2. Collation Support | https://www.postgresql.org/docs/16/collation.html | `16/collation.html` | 2026-12-05 | PostgreSQL License |
| 282 | 24.3. Character Set Support | https://www.postgresql.org/docs/16/multibyte.html | `16/multibyte.html` | 2026-12-05 | PostgreSQL License |
| 283 | 25.1. Routine Vacuuming | https://www.postgresql.org/docs/16/routine-vacuuming.html | `16/routine-vacuuming.html` | 2026-12-05 | PostgreSQL License |
| 284 | 25.2. Routine Reindexing | https://www.postgresql.org/docs/16/routine-reindex.html | `16/routine-reindex.html` | 2026-12-05 | PostgreSQL License |
| 285 | 25.3. Log File Maintenance | https://www.postgresql.org/docs/16/logfile-maintenance.html | `16/logfile-maintenance.html` | 2026-12-05 | PostgreSQL License |
| 286 | 26.1. SQL Dump | https://www.postgresql.org/docs/16/backup-dump.html | `16/backup-dump.html` | 2026-12-05 | PostgreSQL License |
| 287 | 26.2. File System Level Backup | https://www.postgresql.org/docs/16/backup-file.html | `16/backup-file.html` | 2026-12-05 | PostgreSQL License |
| 288 | 26.3. Continuous Archiving and Point-in-Time Recovery (PITR) | https://www.postgresql.org/docs/16/continuous-archiving.html | `16/continuous-archiving.html` | 2026-12-05 | PostgreSQL License |
| 289 | 27.1. Comparison of Different Solutions | https://www.postgresql.org/docs/16/different-replication-solutions.html | `16/different-replication-solutions.html` | 2026-12-05 | PostgreSQL License |
| 290 | 27.2. Log-Shipping Standby Servers | https://www.postgresql.org/docs/16/warm-standby.html | `16/warm-standby.html` | 2026-12-05 | PostgreSQL License |
| 291 | 27.3. Failover | https://www.postgresql.org/docs/16/warm-standby-failover.html | `16/warm-standby-failover.html` | 2026-12-05 | PostgreSQL License |
| 292 | 27.4. Hot Standby | https://www.postgresql.org/docs/16/hot-standby.html | `16/hot-standby.html` | 2026-12-05 | PostgreSQL License |
| 293 | 28.1. Standard Unix Tools | https://www.postgresql.org/docs/16/monitoring-ps.html | `16/monitoring-ps.html` | 2026-12-05 | PostgreSQL License |
| 294 | 28.2. The Cumulative Statistics System | https://www.postgresql.org/docs/16/monitoring-stats.html | `16/monitoring-stats.html` | 2026-12-05 | PostgreSQL License |
| 295 | 28.3. Viewing Locks | https://www.postgresql.org/docs/16/monitoring-locks.html | `16/monitoring-locks.html` | 2026-12-05 | PostgreSQL License |
| 296 | 28.4. Progress Reporting | https://www.postgresql.org/docs/16/progress-reporting.html | `16/progress-reporting.html` | 2026-12-05 | PostgreSQL License |
| 297 | 28.5. Dynamic Tracing | https://www.postgresql.org/docs/16/dynamic-trace.html | `16/dynamic-trace.html` | 2026-12-05 | PostgreSQL License |
| 298 | 29.1. Determining Disk Usage | https://www.postgresql.org/docs/16/disk-usage.html | `16/disk-usage.html` | 2026-12-05 | PostgreSQL License |
| 299 | 29.2. Disk Full Failure | https://www.postgresql.org/docs/16/disk-full.html | `16/disk-full.html` | 2026-12-05 | PostgreSQL License |
| 300 | 30.1. Reliability | https://www.postgresql.org/docs/16/wal-reliability.html | `16/wal-reliability.html` | 2026-12-05 | PostgreSQL License |
| 301 | 30.2. Data Checksums | https://www.postgresql.org/docs/16/checksums.html | `16/checksums.html` | 2026-12-05 | PostgreSQL License |
| 302 | 30.3. Write-Ahead Logging (WAL) | https://www.postgresql.org/docs/16/wal-intro.html | `16/wal-intro.html` | 2026-12-05 | PostgreSQL License |
| 303 | 30.4. Asynchronous Commit | https://www.postgresql.org/docs/16/wal-async-commit.html | `16/wal-async-commit.html` | 2026-12-05 | PostgreSQL License |
| 304 | 30.5. WAL Configuration | https://www.postgresql.org/docs/16/wal-configuration.html | `16/wal-configuration.html` | 2026-12-05 | PostgreSQL License |
| 305 | 30.6. WAL Internals | https://www.postgresql.org/docs/16/wal-internals.html | `16/wal-internals.html` | 2026-12-05 | PostgreSQL License |
| 306 | 31.1. Publication | https://www.postgresql.org/docs/16/logical-replication-publication.html | `16/logical-replication-publication.html` | 2026-12-05 | PostgreSQL License |
| 307 | 31.2. Subscription | https://www.postgresql.org/docs/16/logical-replication-subscription.html | `16/logical-replication-subscription.html` | 2026-12-05 | PostgreSQL License |
| 308 | 31.3. Row Filters | https://www.postgresql.org/docs/16/logical-replication-row-filter.html | `16/logical-replication-row-filter.html` | 2026-12-05 | PostgreSQL License |
| 309 | 31.4. Column Lists | https://www.postgresql.org/docs/16/logical-replication-col-lists.html | `16/logical-replication-col-lists.html` | 2026-12-05 | PostgreSQL License |
| 310 | 31.5. Conflicts | https://www.postgresql.org/docs/16/logical-replication-conflicts.html | `16/logical-replication-conflicts.html` | 2026-12-05 | PostgreSQL License |
| 311 | 31.6. Restrictions | https://www.postgresql.org/docs/16/logical-replication-restrictions.html | `16/logical-replication-restrictions.html` | 2026-12-05 | PostgreSQL License |
| 312 | 31.7. Architecture | https://www.postgresql.org/docs/16/logical-replication-architecture.html | `16/logical-replication-architecture.html` | 2026-12-05 | PostgreSQL License |
| 313 | 31.8. Monitoring | https://www.postgresql.org/docs/16/logical-replication-monitoring.html | `16/logical-replication-monitoring.html` | 2026-12-05 | PostgreSQL License |
| 314 | 31.9. Security | https://www.postgresql.org/docs/16/logical-replication-security.html | `16/logical-replication-security.html` | 2026-12-05 | PostgreSQL License |
| 315 | 31.10. Configuration Settings | https://www.postgresql.org/docs/16/logical-replication-config.html | `16/logical-replication-config.html` | 2026-12-05 | PostgreSQL License |
| 316 | 32.1. What Is JIT compilation? | https://www.postgresql.org/docs/16/jit-reason.html | `16/jit-reason.html` | 2026-12-05 | PostgreSQL License |
| 317 | 32.2. When to JIT? | https://www.postgresql.org/docs/16/jit-decision.html | `16/jit-decision.html` | 2026-12-05 | PostgreSQL License |
| 318 | 32.4. Extensibility | https://www.postgresql.org/docs/16/jit-extensibility.html | `16/jit-extensibility.html` | 2026-12-05 | PostgreSQL License |
| 319 | 33.1. Running the Tests | https://www.postgresql.org/docs/16/regress-run.html | `16/regress-run.html` | 2026-12-05 | PostgreSQL License |
| 320 | 33.2. Test Evaluation | https://www.postgresql.org/docs/16/regress-evaluation.html | `16/regress-evaluation.html` | 2026-12-05 | PostgreSQL License |
