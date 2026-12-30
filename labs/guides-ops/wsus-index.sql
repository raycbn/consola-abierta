USE SUSDB;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'nclLocalizedPropertyID')
  CREATE NONCLUSTERED INDEX nclLocalizedPropertyID ON dbo.tbLocalizedPropertyForRevision (LocalizedPropertyID);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'nclSupercededUpdateID')
  CREATE NONCLUSTERED INDEX nclSupercededUpdateID ON dbo.tbRevisionSupersedesUpdate (SupersededUpdateID);
