"""Simple web frontend for browsing ontology categories and documents."""

from __future__ import annotations

import base64
import cgi
import csv
import json
import logging
import mimetypes
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "etc" / "config.yaml"
ODMS_SCRIPT = Path(__file__).resolve().with_name("odms.py")

PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>onto-dms</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f4efe8;
      --panel: rgba(255, 252, 248, 0.92);
      --panel-strong: #fffaf4;
      --text: #1f1b17;
      --muted: #6a5f54;
      --accent: #0d6b5f;
      --accent-soft: #dcefe9;
      --line: rgba(65, 54, 44, 0.12);
      --line-strong: rgba(65, 54, 44, 0.24);
      --shadow: 0 18px 60px rgba(58, 37, 12, 0.12);
      --danger: #9d3d2e;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(13, 107, 95, 0.12), transparent 34%),
        radial-gradient(circle at bottom right, rgba(151, 87, 44, 0.16), transparent 28%),
        linear-gradient(180deg, #f9f4ee 0%, var(--bg) 100%);
    }

    .shell {
      display: grid;
      grid-template-columns: minmax(320px, 420px) minmax(420px, 1fr);
      gap: 24px;
      padding: 24px;
    }

    body.document-view .shell {
      grid-template-columns: minmax(0, 1fr);
    }

    body.document-view .sidebar {
      display: none;
    }

    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 24px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(12px);
    }

    .sidebar {
      padding: 20px;
      position: sticky;
      top: 24px;
      max-height: calc(100vh - 48px);
      overflow: auto;
    }

    .content {
      padding: 28px;
      min-height: calc(100vh - 48px);
    }

    .eyebrow {
      margin: 0 0 8px;
      font-size: 0.78rem;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--accent);
    }

    h1 {
      margin: 0;
      font-size: clamp(2rem, 4vw, 3.4rem);
      line-height: 0.95;
      font-weight: 700;
    }

    .subtitle {
      margin: 16px 0 24px;
      color: var(--muted);
      max-width: 48rem;
      line-height: 1.5;
    }

    .summary-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 24px;
    }

    .summary-card {
      background: var(--panel-strong);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 16px;
    }

    .summary-card strong {
      display: block;
      font-size: 1.75rem;
      margin-bottom: 4px;
    }

    .tree-toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 16px;
    }

    .tree-toolbar input {
      width: 100%;
      padding: 12px 14px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: #fff;
      font: inherit;
    }

    #tree {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    details {
      border: 1px solid var(--line);
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.7);
      overflow: hidden;
    }

    summary {
      list-style: none;
      cursor: pointer;
      padding: 12px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }

    summary::-webkit-details-marker { display: none; }

    .summary-main {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }

    .summary-title {
      font-size: 0.98rem;
      font-weight: 700;
    }

    .summary-subtitle {
      color: var(--muted);
      font-size: 0.84rem;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: 999px;
      padding: 0.26rem 0.6rem;
      background: var(--accent-soft);
      color: var(--accent);
      font-size: 0.78rem;
      font-weight: 700;
      white-space: nowrap;
    }

    .branch {
      display: flex;
      flex-direction: column;
      gap: 10px;
      padding: 0 10px 12px 18px;
    }

    .node-button,
    .doc-link,
    .secondary-link,
    .upload-submit {
      font: inherit;
    }

    .node-button {
      width: 100%;
      text-align: left;
      border: 1px solid transparent;
      background: transparent;
      border-radius: 14px;
      padding: 10px 12px;
      color: inherit;
      cursor: pointer;
    }

    .node-button:hover,
    .node-button.is-active {
      border-color: var(--line);
      background: rgba(13, 107, 95, 0.07);
    }

    .node-title {
      display: block;
      font-weight: 700;
      margin-bottom: 2px;
    }

    .node-subtitle {
      display: block;
      color: var(--muted);
      font-size: 0.82rem;
    }

    .detail-card {
      background: var(--panel-strong);
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 22px;
      margin-bottom: 18px;
    }

    .detail-card h2,
    .detail-card h3 {
      margin-top: 0;
    }

    .meta-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }

    .meta-item {
      padding: 12px 14px;
      border-radius: 16px;
      background: #fff;
      border: 1px solid var(--line);
      overflow-wrap: anywhere;
    }

    .meta-item span {
      display: block;
      color: var(--muted);
      font-size: 0.76rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 6px;
    }

    .doc-list {
      display: grid;
      gap: 12px;
    }

    .doc-row {
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 14px 16px;
      background: #fff;
    }

    .doc-row-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 8px;
    }

    .doc-row strong {
      display: block;
    }

    .doc-actions,
    .page-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 16px;
    }

    .doc-link,
    .secondary-link {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 10px 14px;
      border-radius: 999px;
      border: 1px solid var(--line-strong);
      text-decoration: none;
      color: inherit;
      background: #fff;
    }

    .upload-form {
      display: grid;
      gap: 12px;
    }

    .category-form {
      display: grid;
      gap: 12px;
    }

    .input-field {
      width: 100%;
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid var(--line-strong);
      background: #fff;
      color: inherit;
      font: inherit;
    }

    .upload-form input[type="file"] {
      padding: 12px 14px;
      border-radius: 16px;
      border: 1px dashed var(--line-strong);
      background: rgba(255, 255, 255, 0.8);
    }

    .upload-submit {
      justify-self: start;
      padding: 10px 14px;
      border-radius: 999px;
      border: 1px solid transparent;
      background: var(--accent);
      color: #fff;
      cursor: pointer;
    }

    .category-submit {
      justify-self: start;
      padding: 10px 14px;
      border-radius: 999px;
      border: 1px solid var(--line-strong);
      background: #fff;
      color: inherit;
      cursor: pointer;
      font: inherit;
    }

    .upload-submit[disabled] {
      opacity: 0.65;
      cursor: wait;
    }

    .status-message {
      padding: 12px 14px;
      border-radius: 16px;
      border: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.7);
      color: var(--muted);
    }

    .status-message.error {
      color: var(--danger);
      border-color: rgba(157, 61, 46, 0.3);
      background: rgba(157, 61, 46, 0.08);
    }

    .viewer-frame,
    .viewer-image,
    .viewer-text,
    .viewer-fallback {
      width: 100%;
      min-height: 70vh;
      border: 1px solid var(--line);
      border-radius: 18px;
      background: #fff;
    }

    .viewer-frame {
      min-height: 78vh;
    }

    .viewer-image {
      object-fit: contain;
      padding: 12px;
    }

    .viewer-text {
      margin: 0;
      padding: 18px;
      overflow: auto;
      white-space: pre-wrap;
      line-height: 1.45;
    }

    .viewer-fallback {
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      color: var(--muted);
      text-align: center;
    }

    .empty-state {
      padding: 28px;
      border: 1px dashed var(--line);
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.55);
      color: var(--muted);
    }

    @media (max-width: 980px) {
      .shell {
        grid-template-columns: 1fr;
      }

      .sidebar {
        position: static;
        max-height: none;
      }

      .summary-grid,
      .meta-grid {
        grid-template-columns: 1fr;
      }

      .doc-row-header {
        align-items: flex-start;
        flex-direction: column;
      }
    }
  </style>
</head>
<body>
  <div class="shell" id="shell">
    <aside class="panel sidebar" id="sidebar">
      <div class="tree-toolbar">
        <input id="tree-filter" type="search" placeholder="Filter owners, categories, documents">
      </div>
      <div id="tree"></div>
    </aside>
    <main class="panel content" id="content">
      <p class="eyebrow">Ontology Document Browser</p>
      <h1 id="title">onto-dms</h1>
      <p id="subtitle" class="subtitle"></p>
      <section id="summary" class="summary-grid"></section>
      <section id="details"></section>
    </main>
  </div>
  <script>
    const state = {
      payload: null,
      selectedId: null,
      lookup: new Map(),
      activeButton: null,
      currentDocumentToken: null,
    };

    async function bootstrap() {
      const documentToken = getDocumentTokenFromPath();
      if (documentToken) {
        state.currentDocumentToken = documentToken;
        document.body.classList.add('document-view');
        await renderDocumentPage(documentToken);
        return;
      }

      document.body.classList.remove('document-view');
      await reloadTree();
    }

    async function reloadTree(preferredNodeId) {
      const response = await fetch('/api/tree');
      if (!response.ok) {
        throw new Error('Failed to load ontology tree');
      }
      state.payload = await response.json();
      state.lookup = new Map();
      indexNodes(state.payload.owners || []);
      renderShell();
      renderTree();

      const initialId = preferredNodeId
        || state.selectedId
        || ((state.payload.owners || [])[0] || {}).id;
      if (initialId && state.lookup.has(initialId)) {
        selectNode(initialId);
      } else if ((state.payload.owners || [])[0]) {
        selectNode(state.payload.owners[0].id);
      } else {
        renderDetails(null);
      }
    }

    function getDocumentTokenFromPath() {
      const match = window.location.pathname.match(/^\/documents\/([^/]+)$/);
      return match ? decodeURIComponent(match[1]) : null;
    }

    function indexNodes(nodes) {
      nodes.forEach((node) => {
        state.lookup.set(node.id, node);
        (node.documents || []).forEach((documentNode) => {
          state.lookup.set(documentNode.id, documentNode);
        });
        indexNodes(node.children || []);
      });
    }

    function renderShell() {
      const payload = state.payload;
      document.getElementById('title').textContent = payload.title;
      document.getElementById('subtitle').textContent = payload.description;
      document.getElementById('summary').innerHTML = [
        summaryCard(payload.summary.owners, 'Owners'),
        summaryCard(payload.summary.categories, 'Categories'),
        summaryCard(payload.summary.documents, 'Documents'),
      ].join('');
    }

    function summaryCard(value, label) {
      return `<article class="summary-card"><strong>${value}</strong><span>${label}</span></article>`;
    }

    function renderTree() {
      const filterValue = document.getElementById('tree-filter').value.trim().toLowerCase();
      const tree = document.getElementById('tree');
      const owners = (state.payload.owners || [])
        .map((owner) => renderNode(owner, filterValue))
        .filter(Boolean);
      tree.innerHTML = owners.length
        ? owners.join('')
        : '<div class="empty-state">No matching owners, categories, or documents.</div>';
      bindNodeButtons();
    }

    function renderNode(node, filterValue) {
      const haystack = [
        node.name,
        node.fullname,
        node.owner,
        node.superkey,
        ...(node.documents || []).map((doc) => `${doc.name} ${doc.meta.relative_path}`),
      ].join(' ').toLowerCase();
      const childHtml = (node.children || [])
        .map((child) => renderNode(child, filterValue))
        .filter(Boolean)
        .join('');
      const matches = !filterValue || haystack.includes(filterValue) || childHtml;
      if (!matches) {
        return '';
      }

      const documents = (node.documents || []).map((documentNode) => {
        const label = documentNode.meta.mime_type || 'document';
        return `
          <button class="node-button" data-node-id="${documentNode.id}">
            <span class="node-title">${escapeHtml(documentNode.name)}</span>
            <span class="node-subtitle">${escapeHtml(label)} · ${escapeHtml(documentNode.meta.relative_path)}</span>
          </button>
        `;
      }).join('');

      const branch = childHtml || documents ? `<div class="branch">${childHtml}${documents}</div>` : '';
      const subtitle = node.type === 'owner'
        ? `${node.meta.document_count} documents`
        : `${node.owner || 'Unassigned'} · ${node.meta.document_count} documents`;
      return `
        <details open>
          <summary>
            <div class="summary-main">
              <span class="summary-title">${escapeHtml(node.name)}</span>
              <span class="summary-subtitle">${escapeHtml(subtitle)}</span>
            </div>
            <span class="badge">${node.type}</span>
          </summary>
          <div class="branch">
            <button class="node-button" data-node-id="${node.id}">
              <span class="node-title">${escapeHtml(node.fullname || node.name)}</span>
              <span class="node-subtitle">${escapeHtml(node.meta.path_hint || 'Ontology node')}</span>
            </button>
            ${branch}
          </div>
        </details>
      `;
    }

    function bindNodeButtons() {
      document.querySelectorAll('.node-button').forEach((button) => {
        if (button.dataset.bound === '1') {
          return;
        }
        button.dataset.bound = '1';
        button.addEventListener('click', () => selectNode(button.dataset.nodeId, button));
      });
    }

    function selectNode(nodeId, button) {
      state.selectedId = nodeId;
      if (state.activeButton) {
        state.activeButton.classList.remove('is-active');
      }
      state.activeButton = button || document.querySelector(`[data-node-id="${nodeId}"]`);
      if (state.activeButton) {
        state.activeButton.classList.add('is-active');
      }
      renderDetails(state.lookup.get(nodeId));
    }

    function renderDetails(node) {
      const details = document.getElementById('details');
      if (!node) {
        details.innerHTML = '<div class="empty-state">No ontology data found yet. Initialize the ontology or add documents into the generated category folders.</div>';
        return;
      }

      if (node.type === 'document') {
        details.innerHTML = renderDocumentSelection(node);
        return;
      }

      const metaEntries = Object.entries(node.meta || {})
        .filter(([, value]) => value !== null && value !== '' && value !== undefined)
        .map(([key, value]) => `<div class="meta-item"><span>${escapeHtml(key.replace(/_/g, ' '))}</span>${escapeHtml(String(value))}</div>`)
        .join('');

      const ownerEntries = [
        metaPair('Owner', node.owner || 'n/a'),
        metaPair('Key', node.key || 'n/a'),
        metaPair('Parent', node.superkey || 'root'),
        metaPair('Type', node.type),
      ].join('');

      const uploadCard = node.type === 'category' ? renderUploadCard(node) : '';
      const categoryCard = (node.type === 'owner' || node.type === 'category')
        ? renderCategoryCreateCard(node)
        : '';
      const documents = (node.documents || []).length
        ? `<div class="detail-card"><h3>Documents</h3><div class="doc-list">${node.documents.map(renderDocumentRow).join('')}</div></div>`
        : '<div class="detail-card"><h3>Documents</h3><div class="empty-state">No documents stored in this category yet.</div></div>';

      details.innerHTML = `
        <div class="detail-card">
          <p class="eyebrow">${escapeHtml(node.type)}</p>
          <h2>${escapeHtml(node.fullname || node.name)}</h2>
          <p class="subtitle">${escapeHtml(node.description || node.meta.path_hint || 'Ontology node metadata')}</p>
          <div class="meta-grid">${ownerEntries}</div>
        </div>
        <div class="detail-card">
          <h3>Metadata</h3>
          <div class="meta-grid">${metaEntries || '<div class="empty-state">No metadata available.</div>'}</div>
        </div>
        ${uploadCard}
        ${categoryCard}
        ${documents}
      `;
      bindUploadForms();
      bindCategoryForms();
    }

    function renderDocumentSelection(node) {
      const meta = node.meta || {};
      const metaEntries = [
        metaPair('Owner', node.owner || 'n/a'),
        metaPair('Category', node.key || 'n/a'),
        metaPair('Relative path', meta.relative_path || 'n/a'),
        metaPair('MIME type', meta.mime_type || 'application/octet-stream'),
        metaPair('Size', meta.size_display || 'n/a'),
        metaPair('Modified', meta.modified_at || 'n/a'),
      ].join('');
      return `
        <div class="detail-card">
          <p class="eyebrow">document</p>
          <h2>${escapeHtml(node.fullname || node.name)}</h2>
          <p class="subtitle">${escapeHtml(node.description || 'Stored document')}</p>
          <div class="meta-grid">${metaEntries}</div>
          <div class="page-actions">
            <a class="doc-link" href="/documents/${encodeURIComponent(meta.token)}">Open details page</a>
            <a class="secondary-link" href="/documents/content/${encodeURIComponent(meta.token)}?download=1">Download</a>
          </div>
        </div>
      `;
    }

    function renderUploadCard(node) {
      return `
        <div class="detail-card">
          <h3>Add document to category</h3>
          <p class="subtitle">Select a local document and import it into ${escapeHtml(node.owner)} / ${escapeHtml(node.key)} via the CLI storage command.</p>
          <form class="upload-form" data-owner="${escapeHtml(node.owner || '')}" data-superkey="${escapeHtml(node.superkey || '')}" data-key="${escapeHtml(node.key || '')}">
            <input type="file" name="document" required>
            <button class="upload-submit" type="submit">Upload document</button>
            <div class="status-message" data-upload-status>Ready to import a document into this category.</div>
          </form>
        </div>
      `;
    }

    function renderCategoryCreateCard(node) {
      const owner = node.owner || node.name || '';
      const parentKey = node.type === 'category' ? (node.key || '') : '';
      const helper = node.type === 'category'
        ? `Create a sub-category under ${escapeHtml(node.key || '')}.`
        : `Create a root category for owner ${escapeHtml(owner)}.`;
      return `
        <div class="detail-card">
          <h3>Add category</h3>
          <p class="subtitle">${helper}</p>
          <form class="category-form" data-owner="${escapeHtml(owner)}" data-superkey="${escapeHtml(parentKey)}">
            <input class="input-field" name="key" placeholder="Category key (e.g. A9)" required>
            <input class="input-field" name="fullname" placeholder="Full category name" required>
            <button class="category-submit" type="submit">Create category</button>
            <div class="status-message" data-category-status>Ready to create category.</div>
          </form>
        </div>
      `;
    }

    function renderDocumentRow(doc) {
      const meta = doc.meta || {};
      const pairs = [
        ['Relative path', meta.relative_path],
        ['Size', meta.size_display],
        ['MIME type', meta.mime_type],
        ['Modified', meta.modified_at],
        ['Created', meta.created_at],
        ['Accessed', meta.accessed_at],
      ].filter(([, value]) => value)
       .map(([label, value]) => metaPair(label, value))
       .join('');
      return `
        <article class="doc-row">
          <div class="doc-row-header">
            <strong>${escapeHtml(doc.name)}</strong>
            <div class="doc-actions">
              <a class="doc-link" href="/documents/${encodeURIComponent(meta.token)}">Details</a>
              <a class="secondary-link" href="/documents/content/${encodeURIComponent(meta.token)}?download=1">Download</a>
            </div>
          </div>
          <div class="meta-grid">${pairs}</div>
        </article>
      `;
    }

    function bindUploadForms() {
      document.querySelectorAll('.upload-form').forEach((form) => {
        if (form.dataset.bound === '1') {
          return;
        }
        form.dataset.bound = '1';
        form.addEventListener('submit', async (event) => {
          event.preventDefault();
          const input = form.querySelector('input[type="file"]');
          const button = form.querySelector('.upload-submit');
          const status = form.querySelector('[data-upload-status]');
          const file = input.files[0];
          if (!file) {
            updateStatus(status, 'Select a document first.', true);
            return;
          }

          const body = new FormData();
          body.append('owner', form.dataset.owner || '');
          body.append('superkey', form.dataset.superkey || '');
          body.append('key', form.dataset.key || '');
          body.append('document', file, file.name);

          button.disabled = true;
          updateStatus(status, `Uploading ${file.name} ...`, false);
          try {
            const response = await fetch('/documents/upload', {
              method: 'POST',
              body,
            });
            const payload = await response.json();
            if (!response.ok) {
              throw new Error(payload.error || 'Upload failed');
            }
            updateStatus(status, `Imported ${payload.document.name} into ${payload.category.owner} / ${payload.category.key}.`, false);
            input.value = '';
            await reloadTree(`category:${payload.category.owner}:${payload.category.key}`);
          } catch (error) {
            updateStatus(status, error.message, true);
          } finally {
            button.disabled = false;
          }
        });
      });
    }

    function bindCategoryForms() {
      document.querySelectorAll('.category-form').forEach((form) => {
        if (form.dataset.bound === '1') {
          return;
        }
        form.dataset.bound = '1';
        form.addEventListener('submit', async (event) => {
          event.preventDefault();
          const key = (form.querySelector('input[name="key"]').value || '').trim();
          const fullname = (form.querySelector('input[name="fullname"]').value || '').trim();
          const owner = form.dataset.owner || '';
          const superkey = form.dataset.superkey || '';
          const status = form.querySelector('[data-category-status]');
          const button = form.querySelector('.category-submit');

          if (!owner || !key || !fullname) {
            updateStatus(status, 'Owner, key, and fullname are required.', true);
            return;
          }

          button.disabled = true;
          updateStatus(status, `Creating category ${key} ...`, false);
          try {
            const response = await fetch('/categories/create', {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
              },
              body: JSON.stringify({ owner, superkey, key, fullname }),
            });
            const payload = await response.json();
            if (!response.ok) {
              throw new Error(payload.error || 'Category creation failed');
            }
            updateStatus(status, `Created category ${payload.category.key}.`, false);
            form.querySelector('input[name="key"]').value = '';
            form.querySelector('input[name="fullname"]').value = '';
            await reloadTree(`category:${payload.category.owner}:${payload.category.key}`);
          } catch (error) {
            updateStatus(status, error.message, true);
          } finally {
            button.disabled = false;
          }
        });
      });
    }

    function updateStatus(node, message, isError) {
      node.textContent = message;
      node.classList.toggle('error', Boolean(isError));
    }

    async function renderDocumentPage(token) {
      const response = await fetch(`/api/documents/${encodeURIComponent(token)}`);
      if (!response.ok) {
        throw new Error('Failed to load document details');
      }
      const doc = await response.json();

      document.getElementById('title').textContent = doc.name;
      document.getElementById('subtitle').textContent = doc.description || 'Document details';
      document.getElementById('summary').innerHTML = [
        summaryCard(doc.owner || 'n/a', 'Owner'),
        summaryCard(doc.key || 'n/a', 'Category'),
        summaryCard(doc.meta.mime_type || 'unknown', 'MIME type'),
      ].join('');

      const metaEntries = [
        metaPair('Relative path', doc.meta.relative_path || 'n/a'),
        metaPair('Absolute path', doc.meta.absolute_path || 'n/a'),
        metaPair('Size', doc.meta.size_display || 'n/a'),
        metaPair('Created', doc.meta.created_at || 'n/a'),
        metaPair('Modified', doc.meta.modified_at || 'n/a'),
        metaPair('Accessed', doc.meta.accessed_at || 'n/a'),
      ].join('');

      document.getElementById('details').innerHTML = `
        <div class="detail-card">
          <p class="eyebrow">document details</p>
          <h2>${escapeHtml(doc.name)}</h2>
          <p class="subtitle">${escapeHtml(doc.description || 'Stored document')}</p>
          <div class="meta-grid">${metaEntries}</div>
          <div class="page-actions">
            <a class="secondary-link" href="/">Back to tree</a>
            <a class="doc-link" href="/documents/content/${encodeURIComponent(doc.meta.token)}?download=1">Download</a>
          </div>
        </div>
        <div class="detail-card">
          <h3>Viewer</h3>
          <div id="viewer-root"><div class="status-message">Loading viewer ...</div></div>
        </div>
      `;

      renderViewer(doc);
    }

    async function renderViewer(doc) {
      const root = document.getElementById('viewer-root');
      const contentUrl = `/documents/content/${encodeURIComponent(doc.meta.token)}`;
      const mimeType = doc.meta.mime_type || 'application/octet-stream';

      if (mimeType.startsWith('image/')) {
        root.innerHTML = `<img class="viewer-image" src="${contentUrl}" alt="${escapeHtml(doc.name)}">`;
        return;
      }

      if (mimeType === 'application/pdf') {
        root.innerHTML = `<iframe class="viewer-frame" src="${contentUrl}" title="${escapeHtml(doc.name)}"></iframe>`;
        return;
      }

      if (mimeType.startsWith('text/') || mimeType.includes('json') || mimeType.includes('xml')) {
        try {
          const response = await fetch(contentUrl);
          if (!response.ok) {
            throw new Error('Failed to load text content');
          }
          const text = await response.text();
          root.innerHTML = `<pre class="viewer-text">${escapeHtml(text)}</pre>`;
          return;
        } catch (error) {
          root.innerHTML = `<div class="status-message error">${escapeHtml(error.message)}</div>`;
          return;
        }
      }

      root.innerHTML = `
        <div class="viewer-fallback">
          <div>
            <p>Inline preview is not available for ${escapeHtml(mimeType)}.</p>
            <a class="doc-link" href="${contentUrl}?download=1">Download document</a>
          </div>
        </div>
      `;
    }

    function metaPair(label, value) {
      return `<div class="meta-item"><span>${escapeHtml(label)}</span>${escapeHtml(String(value))}</div>`;
    }

    function escapeHtml(value) {
      return String(value)
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#39;');
    }

    document.getElementById('tree-filter').addEventListener('input', renderTree);

    bootstrap().catch((error) => {
      document.getElementById('details').innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
    });
  </script>
</body>
</html>
"""


@dataclass
class AppPaths:
    """Resolved filesystem locations used by the web app."""

    project_root: Path
    app_root: Path
    psv_path: Path
    data_root: Path
    config: dict[str, Any]


def _load_paths() -> AppPaths:
    config: dict[str, Any] = {}
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle) or {}

    app_root = _resolve_config_root(config.get("APP_ROOTDIR"))
    onto_name = config.get("ONTO_NAME", "ontology-minimal2")

    psv_candidates = [
        app_root / "etc" / onto_name / f"{onto_name}.psv",
        PROJECT_ROOT / "etc" / onto_name / f"{onto_name}.psv",
        PROJECT_ROOT / "etc" / "ontology-minimal2" / "ontology-minimal2.psv",
    ]
    data_candidates = [
        app_root / "var" / onto_name / "data",
        PROJECT_ROOT / "var" / onto_name / "data",
    ]

    return AppPaths(
        project_root=PROJECT_ROOT,
        app_root=app_root,
        psv_path=_first_existing_path(psv_candidates, psv_candidates[-1]),
        data_root=_first_existing_path(data_candidates, data_candidates[0]),
        config=config,
    )


def _resolve_config_root(config_root: Any) -> Path:
    if not config_root:
        return PROJECT_ROOT

    candidate = Path(str(config_root)).expanduser()
    if not candidate.is_absolute():
        candidate = (PROJECT_ROOT / candidate).resolve()
    return candidate if candidate.exists() else PROJECT_ROOT


def _first_existing_path(candidates: list[Path], fallback: Path) -> Path:
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return fallback


def _read_rows(psv_path: Path) -> list[dict[str, str]]:
    if not psv_path.exists():
        return []

    with open(psv_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(
            filter(lambda row: row.strip() and not row.lstrip().startswith("#"), handle),
            delimiter="|",
        )
        rows = []
        for row in reader:
            rows.append({
                (key or "").strip(): (value.strip() if isinstance(value, str) else "")
                for key, value in row.items()
            })
        return rows


def _build_payload() -> dict[str, Any]:
    paths = _load_paths()
    rows = _read_rows(paths.psv_path)
    owners: dict[str, dict[str, Any]] = {}
    categories: dict[tuple[str, str], dict[str, Any]] = {}

    for row in rows:
        owner = row.get("owner", "") or "Unassigned"
        key = row.get("key", "")
        superkey = row.get("superkey", "")
        fullname = row.get("fullname", "") or key or owner

        owner_node = owners.setdefault(owner, {
            "id": f"owner:{owner}",
            "type": "owner",
            "name": owner,
            "fullname": f"Owner {owner}",
            "description": f"Categories and documents assigned to owner {owner}.",
            "owner": owner,
            "key": owner,
            "superkey": "",
            "meta": {
                "document_count": 0,
                "category_count": 0,
                "path_hint": str(paths.data_root / owner),
            },
            "children": [],
            "documents": [],
        })

        category_node = {
            "id": f"category:{owner}:{key}",
            "type": "category",
            "name": key,
            "fullname": fullname,
            "description": fullname,
            "owner": owner,
            "key": key,
            "superkey": superkey,
            "meta": {
                "owner": owner,
                "superkey": superkey or "root",
                "document_count": 0,
                "path_hint": str(paths.data_root / owner / superkey / key),
            },
            "children": [],
            "documents": [],
        }
        categories[(owner, key)] = category_node
        owner_node["meta"]["category_count"] += 1

    for (owner, key), category in categories.items():
        parent_key = category.get("superkey", "")
        parent_category = categories.get((owner, parent_key))
        if parent_category:
            parent_category["children"].append(category)
        else:
            owners[owner]["children"].append(category)

    _attach_documents(paths.data_root, owners, categories)
    _sort_tree(list(owners.values()))

    document_count = sum(owner["meta"]["document_count"] for owner in owners.values())
    title_name = paths.config.get("ONTO_NAME", "onto-dms")
    title_domain = paths.config.get("ONTO_DOMAIN", "")
    return {
        "title": title_name,
        "description": (
            f"Browse ontology categories, owners, and stored documents"
            + (f" for {title_domain}." if title_domain else ".")
        ),
        "summary": {
            "owners": len(owners),
            "categories": len(categories),
            "documents": document_count,
        },
        "owners": list(owners.values()),
        "paths": {
            "psv_path": str(paths.psv_path),
            "data_root": str(paths.data_root),
        },
    }


def _attach_documents(
    data_root: Path,
    owners: dict[str, dict[str, Any]],
    categories: dict[tuple[str, str], dict[str, Any]],
) -> None:
    if not data_root.exists():
        return

    for owner_name, owner_node in owners.items():
        owner_root = data_root / owner_name
        if not owner_root.exists():
            continue

        for category in categories.values():
            if category["owner"] != owner_name:
                continue

            category_path = data_root / owner_name / category["superkey"] / category["key"]
            if not category_path.exists():
                continue

            documents = []
            for path in sorted(category_path.rglob("*")):
                if not path.is_file() or path.name == "README.md":
                    continue
                documents.append(_document_node(path, data_root, category))

            category["documents"] = documents
            category["meta"]["document_count"] = len(documents)
            owner_node["meta"]["document_count"] += len(documents)


def _document_node(path: Path, data_root: Path, category: dict[str, Any]) -> dict[str, Any]:
    stat = path.stat()
    mime_type, _ = mimetypes.guess_type(path.name)
    relative_path = str(path.relative_to(data_root))
    token = _encode_path_token(relative_path)
    return {
        "id": f"document:{relative_path}",
        "type": "document",
        "name": path.name,
        "fullname": path.name,
        "description": f"Stored document in category {category['key']}.",
        "owner": category["owner"],
        "key": category["key"],
        "superkey": category["superkey"],
        "meta": {
            "token": token,
            "relative_path": relative_path,
            "absolute_path": str(path),
            "size_bytes": stat.st_size,
            "size_display": _format_size(stat.st_size),
            "mime_type": mime_type or "application/octet-stream",
            "created_at": _iso_timestamp(stat.st_ctime),
            "modified_at": _iso_timestamp(stat.st_mtime),
            "accessed_at": _iso_timestamp(stat.st_atime),
        },
        "children": [],
        "documents": [],
    }


def _sort_tree(nodes: list[dict[str, Any]]) -> None:
    nodes.sort(key=lambda node: (node["name"], node["fullname"]))
    for node in nodes:
        node["children"].sort(key=lambda child: (child["name"], child["fullname"]))
        node["documents"].sort(key=lambda document: document["name"])
        _sort_tree(node["children"])


def _find_document_by_token(payload: dict[str, Any], token: str) -> dict[str, Any] | None:
    stack = list(payload.get("owners", []))
    while stack:
        node = stack.pop()
        for document in node.get("documents", []):
            if document.get("meta", {}).get("token") == token:
                return document
        stack.extend(node.get("children", []))
    return None


def _encode_path_token(relative_path: str) -> str:
    return base64.urlsafe_b64encode(relative_path.encode("utf-8")).decode("ascii").rstrip("=")


def _decode_path_token(token: str, data_root: Path) -> Path:
    padding = "=" * (-len(token) % 4)
    relative_path = base64.urlsafe_b64decode((token + padding).encode("ascii")).decode("utf-8")
    candidate = (data_root / relative_path).resolve()
    data_root_resolved = data_root.resolve()
    candidate.relative_to(data_root_resolved)
    return candidate


def _iso_timestamp(value: float) -> str:
    return datetime.fromtimestamp(value).isoformat(sep=" ", timespec="seconds")


def _format_size(size: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
        value /= 1024
    return f"{size} B"


def _invoke_store_add_document(owner: str, superkey: str, key: str, source_path: Path, name: str) -> dict[str, Any]:
    command = [
        sys.executable,
        str(ODMS_SCRIPT),
        "store",
        "add-document",
        "--owner",
        owner,
        "--superkey",
        superkey,
        "--key",
        key,
        "--source",
        str(source_path),
        "--name",
        name,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "document import failed").strip())

    try:
        return json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("document import returned invalid metadata") from exc


def _invoke_store_add_category(owner: str, superkey: str, key: str, fullname: str) -> dict[str, Any]:
    command = [
        sys.executable,
        str(ODMS_SCRIPT),
        "store",
        "add-category",
        "--owner",
        owner,
        "--superkey",
        superkey,
        "--key",
        key,
        "--fullname",
        fullname,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "category creation failed").strip())

    try:
        return json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("category creation returned invalid metadata") from exc


class OntologyRequestHandler(BaseHTTPRequestHandler):
    """Serve the ontology browser UI and JSON payload."""

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/" or parsed.path.startswith("/documents/") and not parsed.path.startswith("/documents/content/"):
            self._send_html(PAGE_HTML)
            return
        if parsed.path == "/api/tree":
            self._send_json(_build_payload())
            return
        if parsed.path.startswith("/api/documents/"):
            token = parsed.path.removeprefix("/api/documents/")
            self._handle_document_meta(token)
            return
        if parsed.path.startswith("/documents/content/"):
            token = parsed.path.removeprefix("/documents/content/")
            self._handle_document_content(token, parse_qs(parsed.query))
            return
        if parsed.path == "/health":
            self._send_json({"status": "ok"})
            return
        self.send_error(404, "Not Found")

    def do_POST(self):
      parsed = urlparse(self.path)
      if parsed.path == "/documents/upload":
        self._handle_document_upload()
        return
      if parsed.path == "/categories/create":
        self._handle_category_create()
        return
      self.send_error(404, "Not Found")

    def log_message(self, fmt: str, *args: Any) -> None:
        pass

    def _handle_document_meta(self, token: str) -> None:
        payload = _build_payload()
        document = _find_document_by_token(payload, token)
        if not document:
            self.send_error(404, "Document not found")
            return
        self._send_json(document)

    def _handle_document_content(self, token: str, query: dict[str, list[str]]) -> None:
        paths = _load_paths()
        try:
            document_path = _decode_path_token(token, paths.data_root)
        except Exception:
            self.send_error(400, "Invalid document token")
            return

        if not document_path.exists() or not document_path.is_file():
            self.send_error(404, "Document not found")
            return

        mime_type, _ = mimetypes.guess_type(document_path.name)
        content_type = mime_type or "application/octet-stream"
        payload = document_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        disposition = "attachment" if query.get("download") else "inline"
        self.send_header("Content-Disposition", f'{disposition}; filename="{document_path.name}"')
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _handle_document_upload(self) -> None:
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self._send_json({"error": "multipart/form-data is required"}, status=400)
            return

        form = cgi.FieldStorage(
            fp=self.rfile,
            headers=self.headers,
            environ={
                "REQUEST_METHOD": "POST",
                "CONTENT_TYPE": content_type,
            },
        )

        owner = (form.getfirst("owner") or "").strip()
        superkey = (form.getfirst("superkey") or "").strip()
        key = (form.getfirst("key") or "").strip()
        upload_field = form["document"] if "document" in form else None
        if not owner or not key or upload_field is None or not getattr(upload_field, "file", None):
            self._send_json({"error": "owner, key, and document are required"}, status=400)
            return

        file_name = Path(upload_field.filename or "document.bin").name
        temp_path = None
        try:
            suffix = Path(file_name).suffix
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
                temp_path = Path(handle.name)
                handle.write(upload_field.file.read())

            result = _invoke_store_add_document(owner, superkey, key, temp_path, file_name)
            payload = _build_payload()
            document = _find_document_by_token(payload, _encode_path_token(result["relative_target"]))
            self._send_json({
                "status": "ok",
                "category": {
                    "owner": owner,
                    "superkey": superkey,
                    "key": key,
                },
                "document": document,
            })
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink(missing_ok=True)

    def _handle_category_create(self) -> None:
        data = self._read_json_body()
        owner = str(data.get("owner", "")).strip()
        superkey = str(data.get("superkey", "")).strip()
        key = str(data.get("key", "")).strip()
        fullname = str(data.get("fullname", "")).strip()

        if not owner or not key or not fullname:
            self._send_json({"error": "owner, key, and fullname are required"}, status=400)
            return

        try:
            _invoke_store_add_category(owner, superkey, key, fullname)
            self._send_json({
                "status": "ok",
                "category": {
                    "owner": owner,
                    "superkey": superkey,
                    "key": key,
                    "fullname": fullname,
                },
            })
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def _read_json_body(self) -> dict[str, Any]:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return {}
        if content_length <= 0:
            return {}

        raw = self.rfile.read(content_length)
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _send_html(self, body: str) -> None:
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def web_start(args=None):
    """Start the ontology browser web server."""

    host = getattr(args, "host", "127.0.0.1")
    port = getattr(args, "port", 8000)

    server = ThreadingHTTPServer((host, port), OntologyRequestHandler)
    logging.info("Serving ontology browser on http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logging.info("Stopping ontology browser")
    finally:
        server.server_close()
