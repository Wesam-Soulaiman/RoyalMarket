import { Alert, Box, Button, Container, Stack, Typography } from '@mui/material';
import { isUnauthorized } from '@royalmarket/api-client';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { Navigate, Outlet } from 'react-router-dom';

import { FullPageLoader } from '@/components/FullPageLoader';
import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

export function RequireAuth() {
  const userQuery = useCurrentUser();

  if (userQuery.isPending) return <FullPageLoader />;
  if (userQuery.error && isUnauthorized(userQuery.error)) {
    return <Navigate to="/login" replace />;
  }
  if (userQuery.error || !userQuery.data) {
    return <QueryError onRetry={() => void userQuery.refetch()} />;
  }

  return <Outlet />;
}

export function RedirectIfAuthenticated() {
  const userQuery = useCurrentUser();

  if (userQuery.isPending) return <FullPageLoader />;
  if (userQuery.data) return <Navigate to="/" replace />;
  return <Outlet />;
}

export function RequireEmployeeMembership() {
  const { t } = useTranslation();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const selectOrganization = useOrganizationStore((state) => state.selectOrganization);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;

  useEffect(() => {
    if (membership && membership.organization.id !== selectedOrganizationId) {
      selectOrganization(membership.organization.id);
    }
  }, [membership, selectOrganization, selectedOrganizationId]);

  if (!membership) {
    return <CenteredMessage title={t('noStoreTitle')} message={t('noStoreMessage')} />;
  }

  return <Outlet />;
}

export function RequirePermission({ code }: { code: string }) {
  const { t } = useTranslation();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;

  if (!hasPermission(membership, code)) {
    return <CenteredMessage title={t('noAccessTitle')} message={t('noAccessMessage')} />;
  }

  return <Outlet />;
}

export function RequireAnyPermission({ codes }: { codes: string[] }) {
  const { t } = useTranslation();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;

  if (!codes.some((code) => hasPermission(membership, code))) {
    return <CenteredMessage title={t('noAccessTitle')} message={t('noAccessMessage')} />;
  }

  return <Outlet />;
}

function QueryError({ onRetry }: { onRetry: () => void }) {
  const { t } = useTranslation();
  return (
    <Container maxWidth="sm" sx={{ py: 10 }}>
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" onClick={onRetry}>
            {t('retry')}
          </Button>
        }
      >
        {t('auth:genericError')}
      </Alert>
    </Container>
  );
}

function CenteredMessage({ title, message }: { title: string; message: string }) {
  return (
    <Box component="main" sx={{ minHeight: '100vh', display: 'grid', placeItems: 'center', p: 3 }}>
      <Stack spacing={1} sx={{ textAlign: 'center', maxWidth: 460 }}>
        <Typography variant="h2">{title}</Typography>
        <Typography color="text.secondary">{message}</Typography>
      </Stack>
    </Box>
  );
}
