import { createBrowserRouter, type RouteObject } from 'react-router'

import { AcceptInvitePage } from '@/features/auth/accept-invite-page'
import { ForgotPasswordPage } from '@/features/auth/forgot-password-page'
import { RequireAuth, RequirePlatformStaff, RequireTenant } from '@/features/auth/guards'
import { LoginPage } from '@/features/auth/login-page'
import { ResetPasswordPage } from '@/features/auth/reset-password-page'
import { SelectIspPage } from '@/features/auth/select-isp-page'
import { TwoFactorSetupPage } from '@/features/auth/two-factor-setup-page'
import { BrandingPage } from '@/features/platform/branding-page'
import { AuditPage } from '@/features/settings/audit-page'
import { SecurityPage } from '@/features/settings/security-page'
import {
  RequireCapability,
  SettingsIndex,
  SettingsLayout,
} from '@/features/settings/settings-layout'
import { TeamPage } from '@/features/settings/team-page'
import { AppLayout } from '@/features/shell/app-layout'
import { HomePage } from '@/features/shell/home-page'
import { ispNav } from '@/features/shell/nav'
import { NotFoundPage, PlaceholderPage } from '@/features/shell/placeholder-page'

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  { path: '/forgot-password', element: <ForgotPasswordPage /> },
  { path: '/reset-password', element: <ResetPasswordPage /> },
  { path: '/accept-invite', element: <AcceptInvitePage /> },
  {
    element: <RequireAuth />,
    children: [
      { path: '/select-isp', element: <SelectIspPage /> },
      { path: '/setup-two-factor', element: <TwoFactorSetupPage /> },
      {
        element: <AppLayout />,
        children: [
          { path: '/security', element: <SecurityPage /> },
          {
            element: <RequireTenant />,
            children: [
              { index: true, element: <HomePage /> },
              ...ispNav.slice(1).map((item) => ({
                path: item.to,
                element: <PlaceholderPage item={item} />,
              })),
              {
                path: '/settings',
                element: <SettingsLayout />,
                children: [
                  { index: true, element: <SettingsIndex /> },
                  {
                    element: <RequireCapability capability="staff.view" />,
                    children: [{ path: 'team', element: <TeamPage /> }],
                  },
                  {
                    element: <RequireCapability capability="audit.view" />,
                    children: [{ path: 'audit', element: <AuditPage /> }],
                  },
                ],
              },
            ],
          },
          {
            element: <RequirePlatformStaff />,
            children: [{ path: '/platform/branding', element: <BrandingPage /> }],
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
