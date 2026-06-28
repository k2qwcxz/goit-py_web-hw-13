from django.shortcuts import render, redirect
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required

# Create your views here.
from .utils import get_mongodb


def main(request, page=1):
    db = get_mongodb()
    quotes = db.quotes.find()
    per_page = 10
    paginator = Paginator(list(quotes), per_page)
    quotes_on_page = paginator.page(page)
    return render(request, 'quotes/index.html', context={'quotes': quotes_on_page})


@login_required
def add_author(request):
    if request.method == 'POST':
        fullname = request.POST.get('fullname')
        born_date = request.POST.get('born_date')
        born_location = request.POST.get('born_location')
        description = request.POST.get('description')
        db = get_mongodb()
        db.authors.insert_one({
            'fullname': fullname,
            'born_date': born_date,
            'born_location': born_location,
            'description': description,
        })
        return redirect('quotes:root')
    return render(request, 'quotes/add_author.html')

@login_required
def add_quote(request):
    db = get_mongodb()
    authors = list(db.authors.find())
    for author in authors:
        author['id'] = str(author['_id'])
    if request.method == 'POST':
        quote_text = request.POST.get('quote')
        author_id = request.POST.get('author')
        tags = request.POST.get('tags', '').split(',')
        tags = [t.strip() for t in tags if t.strip()]
        db.quotes.insert_one({
            'quote': quote_text,
            'author': author_id,
            'tags': tags,
        })
        return redirect('quotes:root')
    return render(request, 'quotes/add_quote.html', {'authors': authors})

def author_detail(request, author_id):
    db = get_mongodb()
    from bson.objectid import ObjectId
    author = db.authors.find_one({'_id': ObjectId(author_id)})
    return render(request, 'quotes/author_detail.html', {'author': author})
