import { Breadcrumbs as MantineBreadcrumbs, Anchor } from '@mantine/core'
import { Link } from 'react-router-dom'

export interface BreadcrumbItem {
  label: string
  href?: string
}

export function Breadcrumbs({ items }: { items: BreadcrumbItem[] }) {
  return (
    <MantineBreadcrumbs mb="md">
      {items.map((item, i) =>
        item.href ? (
          <Anchor component={Link} to={item.href} key={i}>
            {item.label}
          </Anchor>
        ) : (
          <span key={i}>{item.label}</span>
        )
      )}
    </MantineBreadcrumbs>
  )
}
