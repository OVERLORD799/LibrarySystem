-- Stable ordering for source/restore comparison. Never query user data for the schema export.
SET NOCOUNT ON;
DECLARE @schema nvarchar(max) = (
SELECT
  (SELECT SCHEMA_NAME(t.schema_id) AS [schema], t.name AS [table], c.column_id AS ordinal, c.name AS [column],
          CASE WHEN typ.name='timestamp' THEN 'rowversion'
               WHEN typ.name='nvarchar' THEN CONCAT(typ.name,'(',c.max_length / 2,')')
               WHEN typ.name='varchar' THEN CONCAT(typ.name,'(',c.max_length,')')
               WHEN typ.name='datetime2' THEN CONCAT(typ.name,'(',c.scale,')')
               ELSE typ.name END AS [sqlType],
          c.max_length AS maxBytes,c.precision AS [precision],c.scale,c.is_nullable AS nullable,
          c.is_identity AS [identity],CONVERT(int,ic.seed_value) AS identitySeed,
          CONVERT(int,ic.increment_value) AS identityIncrement,dc.definition AS [default],c.collation_name AS collationName
   FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
   JOIN sys.types typ ON typ.user_type_id=c.user_type_id
   LEFT JOIN sys.identity_columns ic ON ic.object_id=t.object_id AND ic.column_id=c.column_id
   LEFT JOIN sys.default_constraints dc ON dc.object_id=c.default_object_id
   WHERE t.is_ms_shipped=0 ORDER BY t.name,c.column_id FOR JSON PATH,INCLUDE_NULL_VALUES) AS [columns],
  (SELECT t.name AS [table],i.name,i.type_desc AS [type],i.is_primary_key AS primaryKey,
          i.is_unique AS [unique],i.is_unique_constraint AS uniqueConstraint,
          i.is_disabled AS [disabled],i.filter_definition AS [filter],
          (SELECT COL_NAME(k.object_id,k.column_id) AS [column],k.key_ordinal AS ordinal,
                  k.is_descending_key AS descendingKey,k.is_included_column AS included
           FROM sys.index_columns k WHERE k.object_id=i.object_id AND k.index_id=i.index_id
           ORDER BY k.index_column_id FOR JSON PATH) AS [columns]
   FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
   WHERE t.is_ms_shipped=0 AND i.index_id>0 ORDER BY t.name,i.name FOR JSON PATH,INCLUDE_NULL_VALUES) AS indexes,
  (SELECT fk.name,OBJECT_NAME(fk.parent_object_id) AS [table],COL_NAME(fk.parent_object_id,k.parent_column_id) AS [column],
          OBJECT_NAME(fk.referenced_object_id) AS referencedTable,
          COL_NAME(fk.referenced_object_id,k.referenced_column_id) AS referencedColumn,
          fk.delete_referential_action_desc AS deleteAction,fk.update_referential_action_desc AS updateAction,
          fk.is_disabled AS [disabled],fk.is_not_trusted AS notTrusted
   FROM sys.foreign_keys fk JOIN sys.foreign_key_columns k ON k.constraint_object_id=fk.object_id
   ORDER BY fk.name,k.constraint_column_id FOR JSON PATH) AS foreignKeys,
  (SELECT OBJECT_NAME(parent_object_id) AS [table],name,definition,is_disabled AS [disabled],is_not_trusted AS notTrusted
   FROM sys.check_constraints ORDER BY name FOR JSON PATH) AS checks,
  (SELECT OBJECT_NAME(parent_object_id) AS [table],name,definition FROM sys.default_constraints
   ORDER BY name FOR JSON PATH) AS defaults,
  (SELECT name,OBJECT_DEFINITION(object_id) AS definition FROM sys.views WHERE is_ms_shipped=0 ORDER BY name
   FOR JSON PATH) AS views,
  (SELECT name,OBJECT_NAME(parent_id) AS [table],OBJECT_DEFINITION(object_id) AS definition,is_disabled AS [disabled]
   FROM sys.triggers WHERE is_ms_shipped=0 ORDER BY name FOR JSON PATH) AS triggers
FOR JSON PATH,WITHOUT_ARRAY_WRAPPER);
SELECT @schema;
