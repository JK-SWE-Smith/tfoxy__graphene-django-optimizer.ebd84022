import functools

from django.core.exceptions import FieldDoesNotExist
from django.db.models import ForeignKey, Prefetch
from django.db.models.constants import LOOKUP_SEP
from django.db.models.fields.reverse_related import ManyToOneRel
from graphene import InputObjectType
from graphene.types.generic import GenericScalar
from graphene.types.resolver import default_resolver
from graphene_django import DjangoObjectType
from graphql import GraphQLResolveInfo, GraphQLSchema
from graphql.language.ast import (
    FragmentSpreadNode,
    InlineFragmentNode,
    VariableNode,
)
from graphql.type.definition import (
    GraphQLInterfaceType,
    GraphQLUnionType,
)

from graphql.pyutils import Path

from .utils import is_iterable, get_field_def_compat


def query(queryset, info, **options):
    """
    Automatically optimize queries.

    Arguments:
        - queryset (Django QuerySet object) - The queryset to be optimized
        - info (GraphQL GraphQLResolveInfo object) - This is passed by the graphene-django resolve methods
        - **options - optimization options/settings
            - disable_abort_only (boolean) - in case the objecttype contains any extra fields,
                                             then this will keep the "only" optimization enabled.
    """

    return QueryOptimizer(info, **options).optimize(queryset)


class QueryOptimizer(object):
    """
    Automatically optimize queries.
    """

    def __init__(self, info, **options):
        """TODO: Implement this function"""
        self.info = info
        self.schema = info.schema
        self.disable_abort_only = options.get('disable_abort_only', False)
        self.field_asts = info.field_asts
        self.parent_type = info.parent_type
        self.field_name = info.field_name

    def optimize(self, queryset):
        """TODO: Implement this function"""
        if not self.schema:
            return queryset

        graphql_schema = self._get_graphql_schema(self.schema)
        if not graphql_schema:
            return queryset

        parent_type = self.parent_type
        if parent_type is None:
            # Get the root query type
            parent_type = graphql_schema.query_type

        field_def = parent_type.fields.get(self.field_name) if parent_type else None
        if field_def is None:
            return queryset

        field_type = self._get_type(field_def)
        if field_type is None:
            return queryset

        store = QueryOptimizerStore(disable_abort_only=self.disable_abort_only)
        self._optimize_gql_selections(field_type, self.field_asts[0] if self.field_asts else None)

        # Get the model from the field type
        if hasattr(field_type, 'graphene_type'):
            graphene_type = field_type.graphene_type
            if graphene_type and hasattr(graphene_type, '_meta'):
                model = graphene_type._meta.model
                if model:
                    self._optimize_field(store, model, self.field_asts[0] if self.field_asts else None, field_def, parent_type)

        return store.optimize_queryset(queryset)

    def _get_type(self, field_def):
        """TODO: Implement this function"""
        if hasattr(field_def, 'type'):
            field_type = field_def.type
            # Unwrap non-null and list types
            while hasattr(field_type, 'of_type'):
                field_type = field_type.of_type
            return field_type
        return None

    def _get_graphql_schema(self, schema):
        """TODO: Implement this function"""
        if hasattr(schema, 'graphql_schema'):
            return schema.graphql_schema
        return schema

    def _get_possible_types(self, graphql_type):
        """TODO: Implement this function"""
        if isinstance(graphql_type, GraphQLInterfaceType):
            return graphql_type.possible_types
        elif isinstance(graphql_type, GraphQLUnionType):
            return graphql_type.types
        return []

    def _get_base_model(self, graphql_types):
        """TODO: Implement this function"""
        models = []
        for graphql_type in graphql_types:
            if hasattr(graphql_type, 'graphene_type'):
                graphene_type = graphql_type.graphene_type
                if graphene_type and hasattr(graphene_type, '_meta'):
                    model = graphene_type._meta.model
                    if model:
                        models.append(model)

        if not models:
            return None

        # Find the base model (most common parent)
        return models[0] if models else None

    def handle_inline_fragment(self, selection, schema, possible_types, store):
        """TODO: Implement this function"""
        if not selection or not hasattr(selection, 'selection_set'):
            return

        if possible_types:
            # This is a type condition on an interface/union
            for possible_type in possible_types:
                type_name = possible_type.name
                # Check if this fragment matches this type
                if selection.type_condition and selection.type_condition.name.value == type_name:
                    self._optimize_gql_selections(possible_type, selection)
        else:
            # Inline fragment without type condition
            parent_type = self.parent_type
            if parent_type:
                self._optimize_gql_selections(parent_type, selection)

    def handle_fragment_spread(self, store, name, field_type):
        """TODO: Implement this function"""
        # Fragment spreads need to be resolved from the schema's fragments
        fragment = self.schema.fragments.get(name) if self.schema else None
        if fragment:
            self._optimize_gql_selections(field_type, fragment)

    def _optimize_gql_selections(self, field_type, field_ast):
        """TODO: Implement this function"""
        if not field_ast or not hasattr(field_ast, 'selection_set') or not field_ast.selection_set:
            return

        store = QueryOptimizerStore(disable_abort_only=self.disable_abort_only)

        # Get the actual GraphQL type
        if hasattr(field_type, 'graphene_type'):
            graphene_type = field_type.graphene_type
            if graphene_type and hasattr(graphene_type, '_meta'):
                model = graphene_type._meta.model
                if model:
                    for selection in field_ast.selection_set.selections:
                        if isinstance(selection, FieldNode):
                            field_def = None
                            if hasattr(field_type, 'fields'):
                                field_def = field_type.fields.get(selection.name.value)

                            if field_def:
                                self._optimize_field(store, model, selection, field_def, field_type)

        # Handle inline fragments
        for selection in field_ast.selection_set.selections:
            if isinstance(selection, InlineFragmentNode):
                self.handle_inline_fragment(selection, self.schema, None, store)

        return store

    def _optimize_field(self, store, model, selection, field_def, parent_type):
        """TODO: Implement this function"""
        if not selection or not hasattr(selection, 'name'):
            return

        field_name = selection.name.value

        # Check if this is an id field
        if field_name == 'id':
            store.only('pk')
            return

        # Get the model field
        model_field = self._get_model_field_from_name(model, field_name)

        if model_field:
            # Check if it's a foreign key
            if isinstance(model_field, ForeignKey):
                store.select_related(field_name, QueryOptimizerStore(disable_abort_only=self.disable_abort_only))
                # If selecting id of foreign key, only fetch that
                if self._is_foreign_key_id(model_field, field_name):
                    store.only(field_name)
            # Check if it's a reverse relation
            elif hasattr(model_field, 'related_model'):
                # This is a reverse relation (e.g., foreign key on other model)
                related_model = model_field.related_model
                if related_model:
                    # Create a sub-store for prefetch
                    sub_store = QueryOptimizerStore(disable_abort_only=self.disable_abort_only)
                    if hasattr(selection, 'selection_set') and selection.selection_set:
                        for sub_selection in selection.selection_set.selections:
                            if isinstance(sub_selection, FieldNode):
                                sub_field_def = None
                                if hasattr(parent_type, 'fields'):
                                    sub_field_def = parent_type.fields.get(sub_selection.name.value)
                                if sub_field_def:
                                    self._optimize_field(sub_store, related_model, sub_selection, sub_field_def, parent_type)
                    store.prefetch_related(field_name, sub_store, related_model.objects.all())
            else:
                # Regular field
                store.only(field_name)
        else:
            # Try to get optimization hints from resolver
            self._optimize_field_by_name(store, model, selection, field_def)

    def _optimize_field_by_name(self, store, model, selection, field_def):
        """TODO: Implement this function"""
        if not field_def or not hasattr(field_def, 'resolver'):
            return

        resolver = field_def.resolver
        if resolver:
            hints = self._get_optimization_hints(resolver)
            if hints:
                self._optimize_field_by_hints(store, selection, field_def, self.parent_type)

    def _get_optimization_hints(self, resolver):
        """TODO: Implement this function"""
        if resolver is None:
            return None

        # Check for optimization hints on the resolver
        if hasattr(resolver, '_optimization_hints'):
            return resolver._optimization_hints

        # Check if resolver is wrapped with optimization hints
        if hasattr(resolver, '__wrapped__'):
            return self._get_optimization_hints(resolver.__wrapped__)

        return None

    def _get_value(self, info, value):
        """TODO: Implement this function"""
        if isinstance(value, VariableNode):
            variable_name = value.name.value
            return info.variable_values.get(variable_name)
        return value

    def _optimize_field_by_hints(self, store, selection, field_def, parent_type):
        """TODO: Implement this function"""
        hints = self._get_optimization_hints(field_def.resolver)
        if not hints:
            return

        # Apply hints
        if 'select' in hints:
            store.select_related(hints['select'], QueryOptimizerStore(disable_abort_only=self.disable_abort_only))

        if 'prefetch' in hints:
            store.prefetch_related(hints['prefetch'], QueryOptimizerStore(disable_abort_only=self.disable_abort_only), None)

        if 'only' in hints:
            store.only(hints['only'])

    def _add_optimization_hints(self, source, target):
        """TODO: Implement this function"""
        if not hasattr(target, '_optimization_hints'):
            target._optimization_hints = {}

        if hasattr(source, '_optimization_hints'):
            target._optimization_hints.update(source._optimization_hints)

    def _get_name_from_resolver(self, resolver):
        """TODO: Implement this function"""
        if resolver is None:
            return None

        # Try to get the name from the resolver function
        if hasattr(resolver, '__name__'):
            return resolver.__name__

        # Try to get from functools.partial
        if isinstance(resolver, functools.partial):
            return self._get_name_from_resolver(resolver.func)

        return None

    def _is_resolver_for_id_field(self, resolver):
        """TODO: Implement this function"""
        name = self._get_name_from_resolver(resolver)
        return name in ('resolve_id', 'resolve_pk', 'get_id', 'get_pk')

    def _get_model_field_from_name(self, model, name):
        """TODO: Implement this function"""
        try:
            return model._meta.get_field(name)
        except FieldDoesNotExist:
            return None

    def _is_foreign_key_id(self, model_field, name):
        """TODO: Implement this function"""
        if not model_field:
            return False

        # Check if this is a foreign key field
        if isinstance(model_field, ForeignKey):
            # The field name might be like 'user_id' for a ForeignKey
            if name == model_field.name + '_id':
                return True
            # Or it could be the primary key of the related model
            if name == 'id' and hasattr(model_field, 'related_model'):
                return True

        return False

    def _create_resolve_info(self, field_name, field_asts, return_type, parent_type):
        """TODO: Implement this function"""
        # Create a minimal resolve info for sub-queries
        return GraphQLResolveInfo(
            field_name=field_name,
            field_asts=field_asts if isinstance(field_asts, list) else [field_asts],
            return_type=return_type,
            parent_type=parent_type,
            schema=self.schema,
            fragments={},
            root_value=None,
            operation=None,
            variable_values={},
        )


class QueryOptimizerStore:
    def __init__(self, disable_abort_only=False):
        self.select_list = []
        self.prefetch_list = []
        self.only_list = []
        self.disable_abort_only = disable_abort_only

    def select_related(self, name, store):
        if store.select_list:
            for select in store.select_list:
                self.select_list.append(name + LOOKUP_SEP + select)
        else:
            self.select_list.append(name)
        for prefetch in store.prefetch_list:
            if isinstance(prefetch, Prefetch):
                prefetch.add_prefix(name)
            else:
                prefetch = name + LOOKUP_SEP + prefetch
            self.prefetch_list.append(prefetch)
        if self.only_list is not None:
            if store.only_list is None:
                self.abort_only_optimization()
            else:
                for only in store.only_list:
                    self.only_list.append(name + LOOKUP_SEP + only)

    def prefetch_related(self, name, store, queryset):
        if store.select_list or store.only_list:
            queryset = store.optimize_queryset(queryset)
            self.prefetch_list.append(Prefetch(name, queryset=queryset))
        elif store.prefetch_list:
            for prefetch in store.prefetch_list:
                if isinstance(prefetch, Prefetch):
                    prefetch.add_prefix(name)
                else:
                    prefetch = name + LOOKUP_SEP + prefetch
                self.prefetch_list.append(prefetch)
        else:
            self.prefetch_list.append(name)

    def only(self, field):
        if self.only_list is not None:
            self.only_list.append(field)

    def abort_only_optimization(self):
        if not self.disable_abort_only:
            self.only_list = None

    def optimize_queryset(self, queryset):
        if self.select_list:
            queryset = queryset.select_related(*self.select_list)

        if self.prefetch_list:
            queryset = queryset.prefetch_related(*self.prefetch_list)

        if self.only_list:
            queryset = queryset.only(*self.only_list)

        return queryset

    def append(self, store):
        self.select_list += store.select_list
        self.prefetch_list += store.prefetch_list
        if self.only_list is not None:
            if store.only_list is None:
                self.only_list = None
            else:
                self.only_list += store.only_list


# For legacy Django versions:
def _get_path_from_parent(self, parent):
    """
    Return a list of PathInfos containing the path from the parent
    model to the current model, or an empty list if parent is not a
    parent of the current model.
    """
    if hasattr(self, "get_path_from_parent"):
        return self.get_path_from_parent(parent)
    if self.model is parent:
        return []
    model = self.concrete_model
    # Get a reversed base chain including both the current and parent
    # models.
    chain = model._meta.get_base_chain(parent) or []
    chain.reverse()
    chain.append(model)
    # Construct a list of the PathInfos between models in chain.
    path = []
    for i, ancestor in enumerate(chain[:-1]):
        child = chain[i + 1]
        link = child._meta.get_ancestor_link(ancestor)
        path.extend(link.get_reverse_path_info())
    return path
