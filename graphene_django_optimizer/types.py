from graphene.types.definitions import GrapheneObjectType
from graphene_django.types import DjangoObjectType

from .query import query


class OptimizedDjangoObjectType(DjangoObjectType):
    class Meta:
        abstract = True

    @classmethod
    def can_optimize_resolver(cls, resolver_info):
        """Check if the resolver can be optimized based on the resolver info."""
        # Check if resolver_info has the necessary attributes for optimization
        # Typically, we check if we have field selection information
        if not resolver_info:
            return False
    
        # Check for field_nodes which contain the selected fields in the query
        if hasattr(resolver_info, 'field_nodes') and resolver_info.field_nodes:
            return True
    
        # Fallback: check for selection_set
        if hasattr(resolver_info, 'selection_set') and resolver_info.selection_set:
            return True
    
        return False

    @classmethod
    def get_queryset(cls, queryset, info):
        queryset = super(OptimizedDjangoObjectType, cls).get_queryset(queryset, info)
        if not cls.can_optimize_resolver(info):
            queryset = query(queryset, info)
        return queryset
