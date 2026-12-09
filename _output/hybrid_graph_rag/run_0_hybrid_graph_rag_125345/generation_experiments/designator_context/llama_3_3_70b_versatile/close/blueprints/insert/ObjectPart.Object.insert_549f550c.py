# Node: ObjectPart.Object.insert
# ID: ObjectPart.Object.insert_549f550c
# Score: 0.7763461150357436
# Source: framework

        def insert(self, session: sqlalchemy.orm.session.Session) -> ORMObjectPart:
            obj = self.to_sql()
            metadata = MetaData().insert(session)
            obj.metadata_id = metadata.id
            # try to create the part_of object
            if self.part_of:
                part = self.part_of.insert(session)
                obj.part_of = part.id
            else:
                obj.part_of = None

            session.add(obj)
            session.commit()

            return obj