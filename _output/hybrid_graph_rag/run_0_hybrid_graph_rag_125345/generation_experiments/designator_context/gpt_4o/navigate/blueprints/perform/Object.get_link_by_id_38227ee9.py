# Node: Object.get_link_by_id
# ID: Object.get_link_by_id_38227ee9
# Score: 0.7247999549054902
# Source: framework

    def get_link_by_id(self, id: int) -> str:
        return dict(zip(self.links.values(), self.links.keys()))[id]