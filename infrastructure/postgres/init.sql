create role med_image login password 'image-local-dev';
create role med_restore login password 'restore-local-dev';
create role med_compare login password 'compare-local-dev';
create database image_db owner med_image;
create database restoration_db owner med_restore;
create database comparison_db owner med_compare;
revoke connect on database image_db from public;
revoke connect on database restoration_db from public;
revoke connect on database comparison_db from public;
