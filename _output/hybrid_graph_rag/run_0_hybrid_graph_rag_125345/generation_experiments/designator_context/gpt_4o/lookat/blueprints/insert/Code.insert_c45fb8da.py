# Node: Code.insert
# ID: Code.insert_c45fb8da
# Score: 0.7530875157927506
# Source: framework

    def insert(self, session: sqlalchemy.orm.session.Session) -> ORMCode:
        code = self.to_sql()

        # set foreign key to designator if present
        self_ = self.kwargs.get("self")

        if self_ and getattr(self_, "insert", None):
            designator = self_.insert(session)
            code.designator = designator.id

        # get and set metadata
        metadata = MetaData().insert(session)
        code.metadata_id = metadata.id

        session.add(code)
        session.commit()
        return code